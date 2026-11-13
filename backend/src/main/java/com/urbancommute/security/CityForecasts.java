package com.urbancommute.security;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.PreDestroy;
import jakarta.servlet.http.HttpServletRequest;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

/** Local single-owner, durable queue. Fixed worker actions; never accepts a command/path. */
@Service
public class CityForecasts implements ApplicationRunner {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;
    private final AdapterWorker worker;
    private final Audit audit;
    private final Path root;
    private final TransactionTemplate tx;
    private boolean recovered=false;
    private final ThreadPoolExecutor executor = new ThreadPoolExecutor(1,1,0,TimeUnit.SECONDS,new ArrayBlockingQueue<>(8));
    public CityForecasts(JdbcTemplate jdbc, ObjectMapper mapper, AdapterWorker worker, Audit audit, PlatformTransactionManager manager,
            @Value("${commute.operations.root}") String root) {
        this.jdbc=jdbc; this.mapper=mapper; this.worker=worker; this.audit=audit;
        this.root=Path.of(root).toAbsolutePath().normalize();
        this.tx=new TransactionTemplate(manager);
    }
    @Override public void run(ApplicationArguments args) {
        try { recover(); }
        catch(org.springframework.jdbc.CannotGetJdbcConnectionException | org.springframework.transaction.CannotCreateTransactionException e) {
            org.slf4j.LoggerFactory.getLogger(CityForecasts.class).warn("Task recovery deferred until database is available");
        }
    }
    private synchronized void recover() {
        if(recovered) return;
        // Deployment is a single supervised local backend. Never report an
        // interrupted training as success; a V5 committed pointer remains valid.
        tx.executeWithoutResult(s -> {
            jdbc.update("INSERT INTO security_audit(actor,action,object_id,outcome) SELECT operated_by,'FORECAST_RECOVERED',id,'SERVER_RESTARTED' FROM city_forecast_task WHERE status IN ('WAITING','RUNNING')");
            jdbc.update("UPDATE city_forecast_task SET status='FAILED',active_scope=NULL,error_code='SERVER_RESTARTED',updated_at=UTC_TIMESTAMP(3) WHERE status IN ('WAITING','RUNNING')");
            jdbc.update("UPDATE managed_job SET status='FAILED',error_code='SERVER_RESTARTED',updated_at=UTC_TIMESTAMP(3) WHERE status='RUNNING'");
        });
        recovered=true;
    }
    @PreDestroy public void close() { executor.shutdownNow(); }
    private static String hash(String input) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(input.getBytes(StandardCharsets.UTF_8))); }
        catch(Exception e) { throw new IllegalStateException(e); }
    }
    private JsonNode json(Object value) {
        try { return mapper.readTree(value.toString()); }
        catch(Exception e) { throw new OperationFailure(503,"INVALID_STORED_STATE"); }
    }
    private void identity(String city, String dataset) {
        if(city==null || dataset==null || !city.matches("[a-z][a-z0-9]*(-[a-z0-9]+)*") || !dataset.matches("[a-z][a-z0-9]*(-[a-z0-9]+)*") || city.length()>64 || dataset.length()>64)
            throw new OperationFailure(400,"INVALID_TARGET");
    }
    private List<String> imports(String city, String dataset) {
        List<String> ids=new ArrayList<>();
        for(var row:jdbc.queryForList("SELECT i.id,i.configuration FROM managed_import i JOIN managed_job j ON j.import_id=i.id WHERE j.status='SUCCEEDED' ORDER BY i.id")) {
            var config=json(row.get("configuration")); var review=config.path("review");
            if(config.path("mode").asText().equals("city-upload-v1") && review.path("city_id").asText().equals(city) && review.path("dataset_id").asText().equals(dataset)) ids.add(row.get("id").toString());
        }
        if(ids.isEmpty()) throw new OperationFailure(422,"NO_IMPORTED_CITY_DATA");
        return ids;
    }
    private Map<String,Object> input(String action,String city,String dataset,List<String> ids) {
        return Map.of("action",action,"city",city,"dataset",dataset,"inputs",ids.stream().map(id->root.resolve(id).toString()).toList());
    }
    public Object check(String city,String dataset) {
        recover();
        identity(city,dataset); var ids=imports(city,dataset);
        return worker.run(input("city_check",city,dataset,ids),root,true);
    }
    public Object start(JsonNode body,HttpServletRequest req) {
        final String actor=ManagementActorFilter.require(req);
        recover();
        if(body==null || body.size()!=2 || !body.has("cityId") || !body.has("datasetId")) throw new OperationFailure(400,"INVALID_TARGET");
        String city=body.path("cityId").asText(), dataset=body.path("datasetId").asText();
        identity(city,dataset); var ids=imports(city,dataset);
        String scope=hash(city+"/"+dataset), fingerprint=hash(scope+"/"+String.join(",",ids));
        var existing=jdbc.queryForList("SELECT id FROM city_forecast_task WHERE request_sha256=? OR active_scope=?",fingerprint,scope);
        if(!existing.isEmpty()) return task(existing.getFirst().get("id").toString());
        // Real S7 re-admission before accepting work. No weakened model gate.
        worker.run(input("city_check",city,dataset,ids),root,true);
        String id=UUID.randomUUID().toString();
        try {
            tx.executeWithoutResult(s -> {
                jdbc.update("INSERT INTO city_forecast_task(id,city_id,dataset_id,request_sha256,active_scope,status,operated_by,import_ids) VALUES(?,?,?,?,?,'WAITING',?,?)",
                    id,city,dataset,fingerprint,scope,actor,mapper.valueToTree(ids).toString());
                audit.record(actor,"FORECAST",id,"WAITING",req);
            });
        } catch(org.springframework.dao.DuplicateKeyException e) {
            var winner=jdbc.queryForList("SELECT id FROM city_forecast_task WHERE request_sha256=? OR active_scope=?",fingerprint,scope);
            if(winner.isEmpty()) throw new OperationFailure(409,"ALREADY_STARTED");
            return task(winner.getFirst().get("id").toString());
        }
        enqueue(id,city,dataset,ids);
        return task(id);
    }
    private void enqueue(String id,String city,String dataset,List<String> ids) {
        try { executor.execute(()-> {
            try {
                if(jdbc.update("UPDATE city_forecast_task SET status='RUNNING',updated_at=UTC_TIMESTAMP(3) WHERE id=? AND status='WAITING'",id)!=1) return;
                Path work=root.resolve("forecast-"+id); Files.createDirectories(work);
                var request=new HashMap<>(input("city_train",city,dataset,ids));
                // Fresh attempt directory preserves failed artifacts and permits safe retry.
                request.put("output",work.resolve("run-"+UUID.randomUUID()).toString());
                var result=worker.run(request,work,true);
                tx.executeWithoutResult(s -> {
                    if(jdbc.update("UPDATE city_forecast_task SET status='SUCCEEDED',active_scope=NULL,result=?,error_code=NULL,updated_at=UTC_TIMESTAMP(3) WHERE id=? AND status='RUNNING'",result.toString(),id)==1)
                        event(id,"FORECAST_FINISHED","SUCCEEDED");
                });
            } catch(Exception e) { fail(id,e instanceof OperationFailure f ? f.code : "TRAINING_FAILED"); }
        }); } catch(RejectedExecutionException e) { fail(id,"QUEUE_FULL"); }
    }
    private void event(String id,String action,String outcome) {
        jdbc.update("INSERT INTO security_audit(actor,action,object_id,outcome) SELECT operated_by,?,id,? FROM city_forecast_task WHERE id=?",action,outcome,id);
    }
    private void fail(String id,String code) {
        tx.executeWithoutResult(s -> {
            if(jdbc.update("UPDATE city_forecast_task SET status='FAILED',active_scope=NULL,error_code=?,updated_at=UTC_TIMESTAMP(3) WHERE id=? AND status IN ('WAITING','RUNNING')",code,id)==1)
                event(id,"FORECAST_FINISHED",code);
        });
    }
    public Object retry(String id,HttpServletRequest req) {
        final String actor=ManagementActorFilter.require(req);
        recover();
        var row=task(id); String city=row.get("city_id").toString(),dataset=row.get("dataset_id").toString();
        List<String> ids=new ArrayList<>(); json(row.get("import_ids")).forEach(n->ids.add(n.asText()));
        try {
            tx.executeWithoutResult(s -> {
                if(jdbc.update("UPDATE city_forecast_task SET status='WAITING',active_scope=?,operated_by=?,error_code=NULL,updated_at=UTC_TIMESTAMP(3) WHERE id=? AND status='FAILED'",hash(city+"/"+dataset),actor,id)!=1) throw new OperationFailure(409,"NOT_RETRYABLE");
                audit.record(actor,"FORECAST_RETRY",id,"WAITING",req);
            });
        } catch(org.springframework.dao.DuplicateKeyException e) { throw new OperationFailure(409,"ALREADY_STARTED"); }
        enqueue(id,city,dataset,ids); return task(id);
    }
    public Map<String,Object> task(String id) {
        if(!id.matches("[0-9a-f-]{36}")) throw new OperationFailure(400,"INVALID_ID");
        return withEvents(jdbc.queryForList("SELECT * FROM city_forecast_task WHERE id=?",id).stream().findFirst().orElseThrow(()->new OperationFailure(404,"TASK_NOT_FOUND")));
    }
    private Map<String,Object> withEvents(Map<String,Object> task) {
        task.put("events",jdbc.queryForList("SELECT DATE_FORMAT(occurred_at,'%Y-%m-%dT%H:%i:%s.%fZ') occurredAt,actor,action,outcome FROM security_audit WHERE object_id=? AND action LIKE 'FORECAST%' ORDER BY id DESC LIMIT 100",task.get("id")));
        return task;
    }
    public Object tasks(String city,String dataset) {
        recover();
        identity(city,dataset);
        return jdbc.queryForList("SELECT * FROM city_forecast_task WHERE city_id=? AND dataset_id=? ORDER BY created_at DESC LIMIT 20",city,dataset).stream().map(this::withEvents).toList();
    }
}
