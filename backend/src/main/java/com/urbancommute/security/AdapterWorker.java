package com.urbancommute.security;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class AdapterWorker {
    private final ObjectMapper mapper;
    private final String python, bridge;
    private final Semaphore capacity = new Semaphore(2);
    public AdapterWorker(ObjectMapper mapper, @Value("${commute.operations.python}") String python,
            @Value("${commute.operations.bridge}") String bridge) {
        this.mapper=mapper; this.python=python; this.bridge=bridge;
    }
    public JsonNode run(Map<String,Object> input, Path directory) {
        return run(input,directory,false);
    }
    public JsonNode run(Map<String,Object> input, Path directory, boolean controlledDatabaseTask) {
        if (!capacity.tryAcquire()) throw new OperationFailure(503,"WORKER_BUSY");
        Path result = directory.resolve("worker-" + UUID.randomUUID() + ".json");
        Process process = null;
        var descendants = new java.util.HashSet<ProcessHandle>();
        try {
            ProcessBuilder builder = new ProcessBuilder(python, "-I", Path.of(bridge).toAbsolutePath().toString(), result.toString());
            builder.environment().keySet().removeIf(k -> !(controlledDatabaseTask && k.matches("TEST_DB_(URL|USER|PASSWORD|SCHEMA|SERVER_UUID)")) && k.matches("(?i).*(password|secret|token|cookie|credential).*|DB_.*|TEST_DB_.*|COMMUTE_BOOTSTRAP_.*|GITHUB_.*"));
            builder.redirectOutput(ProcessBuilder.Redirect.DISCARD).redirectError(ProcessBuilder.Redirect.DISCARD);
            process = builder.start();
            try (var out = process.getOutputStream()) { mapper.writeValue(out, input); }
            // Database access alone does not justify a long HTTP-bound preflight.
            // Only the fixed background training action receives 30 minutes.
            long deadline=System.nanoTime()+TimeUnit.SECONDS.toNanos(controlledDatabaseTask && "city_train".equals(input.get("action")) ? 1800 : 45);
            while (true) {
                process.descendants().forEach(descendants::add);
                if(process.waitFor(200,TimeUnit.MILLISECONDS)) break;
                if(System.nanoTime()>deadline) throw new OperationFailure(503,"WORKER_TIMEOUT");
            }
            if (process.exitValue()!=0 || !Files.exists(result)) throw new OperationFailure(503,"WORKER_UNAVAILABLE");
            JsonNode response = mapper.readTree(result.toFile());
            if (!response.path("ok").asBoolean()) {
                String code=response.path("code").asText("ADAPTER_REJECTED");
                if (!java.util.Set.of("MODEL_RUNTIME_MISMATCH","INSUFFICIENT_HISTORY_OR_COVERAGE","DATA_CONFLICT","FILE_CHANGED","CONFIG_CHANGED","CITY_LEVEL_REQUIRED","FILE_METADATA_CONFLICT","AMBIGUOUS_FIELD_MAPPING","NO_VALID_TIME","CITY_FORM_REQUIRES_SYNTHETIC_TEST","CONFIRM_COLLECTION_TIME","CONFIRM_FIELD_MAPPING","CONFIRM_CITY_AND_RIGHTS","CONFIRM_TIMEZONE_AND_SAMPLING").contains(code)) code="ADAPTER_REJECTED";
                throw new OperationFailure(422,code);
            }
            return response.get("value");
        } catch (OperationFailure e) { throw e; }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new OperationFailure(503,"WORKER_UNAVAILABLE"); }
        catch (Exception e) { throw new OperationFailure(503,"WORKER_UNAVAILABLE"); }
        finally {
            // Windows venv python.exe may launch the actual interpreter as a
            // child; retain handles while the parent is alive to prevent orphans.
            descendants.forEach(child -> { if(child.isAlive()) child.destroyForcibly(); });
            if (process!=null && process.isAlive()) { process.destroyForcibly(); try { process.waitFor(5,TimeUnit.SECONDS); } catch(InterruptedException e) { Thread.currentThread().interrupt(); } }
            try { Files.deleteIfExists(result); }
            catch(Exception e) { throw new OperationFailure(503,"CLEANUP_FAILED"); }
            finally { capacity.release(); }
        }
    }
}
