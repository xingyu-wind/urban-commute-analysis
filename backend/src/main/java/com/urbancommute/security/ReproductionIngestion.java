package com.urbancommute.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.PreDestroy;
import jakarta.servlet.http.HttpServletRequest;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

/** Fixed adapters and cache roots; HTTP cannot supply filesystem paths or shell arguments. */
@Service
public class ReproductionIngestion implements ApplicationRunner {
    final JdbcTemplate jdbc;final ObjectMapper mapper;final Audit audit;final TransactionTemplate tx;
    final String python,url,user,password;final Path root,bridge;
    final ExecutorService executor=Executors.newSingleThreadExecutor();
    private boolean recovered;
    public ReproductionIngestion(JdbcTemplate jdbc,ObjectMapper mapper,Audit audit,PlatformTransactionManager manager,
            @Value("${commute.operations.python}") String python,@Value("${spring.datasource.url}") String url,
            @Value("${spring.datasource.username}") String user,@Value("${spring.datasource.password}") String password,
            @Value("${commute.reproduction.ingest:scripts/teacher_web_ingest.py}") String bridge,
            @Value("${commute.reproduction.root:data/private/reproduction-tasks}") String root){
        this.jdbc=jdbc;this.mapper=mapper;this.audit=audit;tx=new TransactionTemplate(manager);this.python=python;this.url=url;this.user=user;this.password=password;this.bridge=Path.of(bridge).toAbsolutePath();this.root=Path.of(root).toAbsolutePath();
    }
    @Override public void run(ApplicationArguments args){try{recover();}catch(org.springframework.jdbc.CannotGetJdbcConnectionException | org.springframework.transaction.CannotCreateTransactionException e){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Source import recovery deferred until database is available");}}
    private synchronized void recover(){if(recovered)return;jdbc.update("UPDATE reproduction_ingest_task SET status='FAILED',active_scope=NULL,error_code='SERVER_RESTARTED' WHERE status IN ('WAITING','RUNNING')");recovered=true;}
    @PreDestroy public void close(){executor.shutdownNow();}
    public Object start(HttpServletRequest req){recover();String actor=ManagementActorFilter.require(req);String id=UUID.randomUUID().toString();
        var existing=jdbc.queryForList("SELECT id FROM reproduction_ingest_task WHERE active_scope='source-cache'");if(!existing.isEmpty())return task(existing.getFirst().get("id").toString());
        try{tx.executeWithoutResult(s->{jdbc.update("INSERT INTO reproduction_ingest_task(id,status,active_scope,actor) VALUES(?,'WAITING','source-cache',?)",id,actor);audit.record(actor,"REPRODUCTION_IMPORT",id,"WAITING",req);});}
        catch(org.springframework.dao.DuplicateKeyException e){var winner=jdbc.queryForList("SELECT id FROM reproduction_ingest_task WHERE active_scope='source-cache'");if(winner.isEmpty())throw new OperationFailure(409,"ALREADY_STARTED");return task(winner.getFirst().get("id").toString());}
        executor.execute(()->{Process process=null;try{
            jdbc.update("UPDATE reproduction_ingest_task SET status='RUNNING',updated_at=UTC_TIMESTAMP(3) WHERE id=?",id);
            Path work=root.resolve("ingest-"+id);Files.createDirectories(work);Path result=work.resolve("result.json");
            var builder=new ProcessBuilder(python,"-I",bridge.toString(),"--output",result.toString());
            builder.environment().keySet().removeIf(k->k.matches("(?i).*(password|secret|token|cookie|credential).*|DB_.*|TEST_DB_.*|GITHUB_.*"));
            builder.environment().putAll(Map.of("DB_URL",url,"DB_USER",user,"DB_PASSWORD",password));builder.redirectErrorStream(true).redirectOutput(work.resolve("ingest.log").toFile());process=builder.start();
            if(!process.waitFor(15,TimeUnit.MINUTES)||process.exitValue()!=0)throw new IllegalStateException();var json=mapper.readTree(result.toFile());
            jdbc.update("UPDATE reproduction_ingest_task SET status='SUCCEEDED',active_scope=NULL,result=?,updated_at=UTC_TIMESTAMP(3) WHERE id=?",json.toString(),id);
        }catch(Exception e){jdbc.update("UPDATE reproduction_ingest_task SET status='FAILED',active_scope=NULL,error_code='IMPORT_FAILED',updated_at=UTC_TIMESTAMP(3) WHERE id=?",id);if(e instanceof InterruptedException)Thread.currentThread().interrupt();}
        finally{if(process!=null&&process.isAlive()){process.descendants().forEach(h->h.destroyForcibly());process.destroyForcibly();}}});return task(id);
    }
    Object task(String id){var row=jdbc.queryForMap("SELECT * FROM reproduction_ingest_task WHERE id=?",id);if(row.get("result")!=null)try{row.put("result",mapper.readTree(row.get("result").toString()));}catch(Exception e){throw new IllegalStateException(e);}return row;}
    public Object tasks(){recover();return Map.of("tasks",jdbc.queryForList("SELECT id FROM reproduction_ingest_task ORDER BY created_at DESC LIMIT 20").stream().map(r->task(r.get("id").toString())).toList());}
}
