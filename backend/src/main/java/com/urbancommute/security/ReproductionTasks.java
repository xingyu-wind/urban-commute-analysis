package com.urbancommute.security;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.PreDestroy;
import jakarta.servlet.http.HttpServletRequest;
import java.nio.file.*;
import java.security.MessageDigest;
import java.time.*;
import java.util.*;
import java.util.concurrent.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ReproductionTasks implements ApplicationRunner {
    final JdbcTemplate jdbc; final ObjectMapper mapper; final ReproductionAnalysis analysis; final Audit audit;
    final TransactionTemplate tx; final String python; final Path script,root;
    final ExecutorService executor=new ThreadPoolExecutor(1,1,0,TimeUnit.SECONDS,new ArrayBlockingQueue<>(16));
    private boolean recovered;
    public ReproductionTasks(JdbcTemplate jdbc,ObjectMapper mapper,ReproductionAnalysis analysis,Audit audit,PlatformTransactionManager manager,
            @Value("${commute.operations.python}") String python,@Value("${commute.reproduction.model:ml/teacher_forecast.py}") String script,
            @Value("${commute.reproduction.root:data/private/reproduction-tasks}") String root) {
        this.jdbc=jdbc;this.mapper=mapper;this.analysis=analysis;this.audit=audit;tx=new TransactionTemplate(manager);this.python=python;this.script=Path.of(script).toAbsolutePath();this.root=Path.of(root).toAbsolutePath();
    }
    @Override public void run(ApplicationArguments args) {try{recover();}catch(org.springframework.jdbc.CannotGetJdbcConnectionException | org.springframework.transaction.CannotCreateTransactionException e){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Reproduction task recovery deferred until database is available");}}
    private synchronized void recover(){if(recovered)return;jdbc.update("UPDATE reproduction_task SET status='FAILED',active_scope=NULL,error_code='SERVER_RESTARTED',updated_at=UTC_TIMESTAMP(3) WHERE status IN ('WAITING','RUNNING')");recovered=true;}
    @PreDestroy public void close(){executor.shutdownNow();}
    static String hash(String value) {try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(java.nio.charset.StandardCharsets.UTF_8)));}catch(Exception e){throw new IllegalStateException(e);}}
    String canonical(Object value) {try{return mapper.writer().with(com.fasterxml.jackson.databind.SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS).writeValueAsString(mapper.convertValue(value,new com.fasterxml.jackson.core.type.TypeReference<TreeMap<String,Object>>(){}));}catch(Exception e){throw new IllegalStateException(e);}}
    public Map<String,Object> trainingInput(String id,String target) {
        var d=analysis.dataset(id);String metric=analysis.metric(d);var rows=analysis.observations(id,null,null);
        if(target!=null&&!target.isBlank())rows=rows.stream().filter(r->r.path("targetId").asText().equals(target)).toList();
        var inputRows=rows;
        var daily=analysis.group(rows,metric,r->r.path("localDate").asText(),"date");
        var series=new ArrayList<Map<String,Object>>();
        for(var day:daily){if(day.get("value")==null)continue;String date=day.get("date").toString();
            if(metric.equals("volume")) {
                var hours=inputRows.stream().filter(r->r.path("localDate").asText().equals(date)).toList();
                if(hours.size()!=24||hours.stream().map(r->r.path("observedAt").asText().substring(11,13)).distinct().count()!=24)continue;
                double sum=hours.stream().mapToDouble(r->r.path("volume").asDouble()).sum();series.add(Map.of("date",date,"value",sum,"sampleCount",24));
            } else series.add(Map.of("date",date,"value",day.get("value"),"sampleCount",day.get("count")));
        }
        // Longest contiguous sequence, latest wins ties; no fabricated missing truth.
        List<Map<String,Object>> best=new ArrayList<>(),current=new ArrayList<>();LocalDate last=null;
        for(var row:series){var date=LocalDate.parse(row.get("date").toString());if(last!=null&&!date.equals(last.plusDays(1)))current=new ArrayList<>();current.add(row);if(current.size()>=best.size())best=new ArrayList<>(current);last=date;}
        if(best.size()<49)throw new OperationFailure(422,"INSUFFICIENT_CONTINUOUS_HISTORY");
        var identity=new LinkedHashMap<String,Object>();for(String k:List.of("cityId","sourceType","timezone"))identity.put(k,d.get(k));identity.put("datasetId",id);identity.put("taskType",metric.equals("volume")?"daily_volume":metric.equals("speedKmh")?"daily_speed":"daily_reference_index");identity.put("unit",metric.equals("volume")?"辆/日":d.get("unit"));identity.put("sourceHashes",List.of(d.get("inputSha256")));identity.put("segmentSelection","longest consecutive observed daily labels; latest wins ties; hourly volume requires 24 distinct hours");
        if(target!=null&&!target.isBlank())identity.put("targetId",target);
        return Map.of("series",best,"identity",identity);
    }
    public Object start(String id,String target,HttpServletRequest req) {
        recover();
        if(target!=null&&target.isBlank())target=null;
        if(target!=null&&target.length()>160)throw new OperationFailure(400,"INVALID_TARGET");
        String actor=ManagementActorFilter.require(req);var input=trainingInput(id,target);String json=canonical(input),sha=hash(json),scope=id+"/"+(target==null?"CITY":target);final String frozenTarget=target;
        var existing=jdbc.queryForList("SELECT id FROM reproduction_task WHERE dataset_id=? AND (active_scope=? OR (input_sha256=? AND status='SUCCEEDED')) ORDER BY created_at DESC LIMIT 1",id,scope,sha);
        if(!existing.isEmpty())return task(existing.getFirst().get("id").toString());
        String task=UUID.randomUUID().toString();
        try {tx.executeWithoutResult(s->{jdbc.update("INSERT INTO reproduction_task(id,dataset_id,target_id,status,active_scope,actor,input_sha256,input) VALUES(?,?,?,'WAITING',?,?,?,?)",task,id,frozenTarget,scope,actor,sha,json);audit.record(actor,"REPRODUCTION_TRAIN",task,"WAITING",req);});}
        catch(org.springframework.dao.DuplicateKeyException e){var winner=jdbc.queryForList("SELECT id FROM reproduction_task WHERE active_scope=?",scope);if(winner.isEmpty())throw new OperationFailure(409,"ALREADY_STARTED");return task(winner.getFirst().get("id").toString());}
        enqueue(task);return task(task);
    }
    void enqueue(String id) {
        try{executor.execute(()->{
            Process p=null;
            try {
                if(jdbc.update("UPDATE reproduction_task SET status='RUNNING',updated_at=UTC_TIMESTAMP(3) WHERE id=? AND status='WAITING'",id)!=1)return;
                var row=task(id);Path work=root.resolve(id).resolve("attempt-"+row.get("attempts"));Files.createDirectories(work);
                Path input=work.resolve("input.json"),output=work.resolve("model");Files.writeString(input,row.get("input").toString(),java.nio.charset.StandardCharsets.UTF_8,StandardOpenOption.CREATE_NEW);
                var builder=new ProcessBuilder(python,"-I",script.toString(),"--input",input.toString(),"--output",output.toString());
                builder.environment().keySet().removeIf(k->k.matches("(?i).*(password|secret|token|cookie|credential).*|DB_.*|TEST_DB_.*|COMMUTE_BOOTSTRAP_.*|GITHUB_.*"));
                builder.redirectErrorStream(true).redirectOutput(work.resolve("training.log").toFile());p=builder.start();
                if(!p.waitFor(30,TimeUnit.MINUTES)){p.descendants().forEach(h->h.destroyForcibly());p.destroyForcibly();throw new IllegalStateException("timeout");}
                if(p.exitValue()!=0)throw new IllegalStateException("worker");
                var result=(com.fasterxml.jackson.databind.node.ObjectNode)mapper.readTree(output.resolve("run.json").toFile());result.set("evaluation",mapper.readTree(output.resolve("evaluation.json").toFile()));result.put("publishedAt",Instant.now().toString());
                if(!row.get("input_sha256").equals(hash(canonical(trainingInput(row.get("dataset_id").toString(),(String)row.get("target_id"))))))throw new IllegalStateException("changed input");
                tx.executeWithoutResult(s->{jdbc.update("UPDATE reproduction_task SET status='SUCCEEDED',active_scope=NULL,result=?,error_code=NULL,updated_at=UTC_TIMESTAMP(3) WHERE id=? AND status='RUNNING'",result.toString(),id);jdbc.update("INSERT INTO security_audit(actor,action,object_id,outcome) SELECT actor,'REPRODUCTION_TRAIN',id,'SUCCEEDED' FROM reproduction_task WHERE id=?",id);});
            }catch(Exception e){jdbc.update("UPDATE reproduction_task SET status='FAILED',active_scope=NULL,error_code=?,updated_at=UTC_TIMESTAMP(3) WHERE id=? AND status IN ('RUNNING','WAITING')",e instanceof InterruptedException?"SERVER_RESTARTED":"TRAINING_FAILED",id);if(e instanceof InterruptedException)Thread.currentThread().interrupt();}
            finally {if(p!=null&&p.isAlive()){p.descendants().forEach(h->h.destroyForcibly());p.destroyForcibly();}}
        });}catch(RejectedExecutionException e){jdbc.update("UPDATE reproduction_task SET status='FAILED',active_scope=NULL,error_code='QUEUE_FULL' WHERE id=?",id);}
    }
    public Map<String,Object> task(String id) {recover();var rows=jdbc.queryForList("SELECT * FROM reproduction_task WHERE id=?",id);if(rows.isEmpty())throw new OperationFailure(404,"TASK_NOT_FOUND");var row=rows.getFirst();for(String k:List.of("input","result"))if(row.get(k)!=null)row.put(k,analysis.parse(row.get(k)));return row;}
    public Object forecast(String id,String target) {recover();analysis.dataset(id);var out=new LinkedHashMap<String,Object>();var tasks=jdbc.queryForList("SELECT id FROM reproduction_task WHERE dataset_id=? AND (target_id <=> ?) ORDER BY created_at DESC LIMIT 20",id,target==null||target.isBlank()?null:target).stream().map(r->task(r.get("id").toString())).toList();out.put("tasks",tasks);
        String currentSha;try{currentSha=hash(canonical(trainingInput(id,target)));}catch(OperationFailure e){currentSha="";}final String fingerprint=currentSha;
        out.put("release",tasks.stream().filter(t->"SUCCEEDED".equals(t.get("status"))&&fingerprint.equals(t.get("input_sha256"))).map(t->t.get("result")).findFirst().orElse(null));return out;}
    public Object retry(String id,HttpServletRequest req) {String actor=ManagementActorFilter.require(req);var row=task(id);String scope=row.get("dataset_id")+"/"+(row.get("target_id")==null?"CITY":row.get("target_id"));try{tx.executeWithoutResult(s->{if(jdbc.update("UPDATE reproduction_task SET status='WAITING',active_scope=?,attempts=attempts+1,actor=?,error_code=NULL,updated_at=UTC_TIMESTAMP(3) WHERE id=? AND status='FAILED' AND attempts<3",scope,actor,id)!=1)throw new OperationFailure(409,"NOT_RETRYABLE");audit.record(actor,"REPRODUCTION_RETRY",id,"WAITING",req);});}catch(org.springframework.dao.DuplicateKeyException e){throw new OperationFailure(409,"ALREADY_STARTED");}enqueue(id);return task(id);}
}
