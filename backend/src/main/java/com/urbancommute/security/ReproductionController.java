package com.urbancommute.security;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.web.bind.annotation.*;

@RestController
public class ReproductionController {
    final ReproductionAnalysis analysis;final ReproductionTasks tasks;final Audit audit;final ReproductionIngestion ingestion;
    public ReproductionController(ReproductionAnalysis analysis,ReproductionTasks tasks,Audit audit,ReproductionIngestion ingestion){this.analysis=analysis;this.tasks=tasks;this.audit=audit;this.ingestion=ingestion;}
    @GetMapping("/api/v1/reproduction/catalog") Object catalog(){return analysis.catalog();}
    @PostMapping("/api/v1/operations/reproduction/import") Object ingest(HttpServletRequest req){return ingestion.start(req);}
    @GetMapping("/api/v1/operations/reproduction/imports") Object ingests(){return ingestion.tasks();}
    @GetMapping("/api/v1/reproduction/warehouse") Object warehouse(@RequestParam String datasetId){
        analysis.dataset(datasetId);Long withdrawn=analysis.jdbc.queryForObject("SELECT COUNT(*) FROM reproduction_observation WHERE dataset_id=? AND withdrawn=TRUE",Long.class,datasetId);
        if(withdrawn!=null&&withdrawn>0){var empty=new java.util.LinkedHashMap<String,Object>();empty.put("release",null);empty.put("items",java.util.Map.of());return empty;}
        // Sort small identities, then read one JSON payload by primary key. Sorting
        // SELECT * can exceed MySQL's sort buffer for a real multi-dataset snapshot.
        var rows=analysis.jdbc.queryForList("SELECT id FROM reproduction_warehouse_release WHERE status='PUBLISHED' ORDER BY created_at DESC,id DESC");
        for(var identity:rows){var row=analysis.jdbc.queryForMap("SELECT * FROM reproduction_warehouse_release WHERE id=?",identity.get("id"));var result=analysis.parse(row.get("result"));if(result.path("datasets").has(datasetId)){row.remove("result");row.put("manifest",analysis.parse(row.get("manifest")));return Map.of("release",row,"items",result.path("datasets").path(datasetId));}}
        var out=new java.util.LinkedHashMap<String,Object>();out.put("release",null);out.put("items",java.util.Map.of());return out;
    }
    @GetMapping("/api/v1/reproduction/analysis") Object analysis(@RequestParam String datasetId,@RequestParam(required=false) String from,@RequestParam(required=false) String to){return analysis.analysis(datasetId,from,to);}
    @GetMapping("/api/v1/reproduction/records") Object records(@RequestParam String datasetId,@RequestParam(defaultValue="ALL") String kind,@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="") String q){return analysis.records(datasetId,kind,page,q);}
    @GetMapping("/api/v1/reproduction/forecast") Object forecast(@RequestParam String datasetId,@RequestParam(required=false) String targetId){return tasks.forecast(datasetId,targetId);}
    @GetMapping("/api/v1/operations/reproduction/tasks/{id}") Object task(@PathVariable String id){return tasks.task(id);}
    @PostMapping("/api/v1/operations/reproduction/forecast") Object start(@RequestBody JsonNode body,HttpServletRequest req){return tasks.start(body.path("datasetId").asText(),body.hasNonNull("targetId")?body.path("targetId").asText():null,req);}
    @PostMapping("/api/v1/operations/reproduction/tasks/{id}/retry") Object retry(@PathVariable String id,HttpServletRequest req){return tasks.retry(id,req);}
    @PostMapping("/api/v1/operations/reproduction/records/{id}/revision") Object revision(@PathVariable String id,@RequestBody JsonNode body,HttpServletRequest req){
        String actor=ManagementActorFilter.require(req),reason=body.path("reason").asText().trim();if(reason.isBlank()||reason.length()>256||!body.path("withdrawn").isBoolean())throw new OperationFailure(400,"INVALID_REVISION");
        var manager=new org.springframework.transaction.support.TransactionTemplate(new org.springframework.jdbc.datasource.DataSourceTransactionManager(analysis.jdbc.getDataSource()));
        manager.executeWithoutResult(s->{if(analysis.jdbc.queryForList("SELECT id FROM reproduction_observation WHERE id=? FOR UPDATE",id).isEmpty())throw new OperationFailure(404,"RECORD_NOT_FOUND");
            analysis.jdbc.update("INSERT INTO reproduction_revision(observation_id,actor,reason,withdrawn) VALUES(?,?,?,?)",id,actor,reason,body.path("withdrawn").asBoolean());
            analysis.jdbc.update("UPDATE reproduction_observation SET withdrawn=? WHERE id=?",body.path("withdrawn").asBoolean(),id);audit.record(actor,"OBSERVATION_REVISION",id,"SUCCESS",req);});return Map.of("revised",true);
    }
}
