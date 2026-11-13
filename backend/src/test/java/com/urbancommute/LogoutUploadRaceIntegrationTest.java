package com.urbancommute;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.urbancommute.security.AdapterWorker;
import com.urbancommute.security.Operations;
import com.urbancommute.web.RequestIdFilter;
import jakarta.servlet.http.HttpServletRequest;
import java.net.*;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.sql.SQLException;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.*;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

/** Actual HTTP/session, MySQL constraints and Python parsing. Spies ONLY gate timing/observe SQL. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(IsolatedMySql.class)
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable(named="RACE_PRIVATE_ROOT", matches=".+")
class LogoutUploadRaceIntegrationTest {
    static final Path PRIVATE = Path.of(IsolatedMySql.required("RACE_PRIVATE_ROOT"));
    static final Path EVIDENCE = Path.of(IsolatedMySql.required("RACE_EVIDENCE"));
    @DynamicPropertySource static void settings(DynamicPropertyRegistry p) {
        IsolatedMySql.properties(p);
        p.add("commute.operations.root", () -> PRIVATE.resolve("imports").toString());
        p.add("spring.servlet.multipart.location", () -> PRIVATE.resolve("multipart").toString());
        p.add("commute.operations.python", () -> IsolatedMySql.required("RACE_PYTHON"));
        p.add("commute.operations.bridge", () -> Path.of("../scripts/s8_adapter_bridge.py").toAbsolutePath().normalize().toString());
    }
    @LocalServerPort int port;
    @Autowired ObjectMapper mapper;
    @Autowired PasswordEncoder encoder;
    @MockitoSpyBean JdbcTemplate jdbc;
    @MockitoSpyBean Operations operations;
    @MockitoSpyBean AdapterWorker worker;
    final String password = UUID.randomUUID().toString(); // Memory only; never in evidence.
    final ThreadLocal<HttpServletRequest> request = new ThreadLocal<>();
    final List<Map<String,Object>> events = new CopyOnWriteArrayList<>();
    final List<Map<String,Object>> failures = new CopyOnWriteArrayList<>();
    final AtomicInteger sequence = new AtomicInteger(), caseNumber = new AtomicInteger(), entries = new AtomicInteger();
    volatile Gate gate;
    static class Gate {
        final CountDownLatch entered = new CountDownLatch(1), release = new CountDownLatch(1);
        volatile Path directory;
        volatile String actorBefore, actorAfter;
    }
    @BeforeAll void prepare() throws Exception {
        Files.createDirectories(PRIVATE.resolve("multipart")); Files.createDirectories(EVIDENCE);
        assertThat(count("managed_import")).isZero();
        for (String name : List.of("race-admin-a", "race-admin-b", "race-reader"))
            jdbc.update("INSERT INTO app_user(username,password_hash,role) VALUES(?,?,?)", name, encoder.encode(password), name.endsWith("reader") ? "READER" : "ADMIN");
    }
    @BeforeEach void observeWithoutReplacingBusinessResults() {
        events.clear(); failures.clear(); sequence.set(0); entries.set(0); gate=null;
        doAnswer(i -> {
            var req = (HttpServletRequest)i.getArgument(1); request.set(req); entries.incrementAndGet();
            event("upload_service_enter", req.getRemoteUser());
            try { return i.callRealMethod(); } finally { event("upload_service_leave", req.getRemoteUser()); request.remove(); }
        }).when(operations).upload(any(), any());
        doAnswer(i -> {
            Map<?,?> input=i.getArgument(0); Gate g=gate;
            if (g!=null && "inspect".equals(input.get("action"))) {
                g.directory=i.getArgument(1); g.actorBefore=request.get().getRemoteUser();
                event("parser_enter_blocked",g.actorBefore); g.entered.countDown();
                if (!g.release.await(20,TimeUnit.SECONDS)) throw new AssertionError("Test gate timed out");
                g.actorAfter=request.get().getRemoteUser(); event("parser_released",g.actorAfter);
            }
            return i.callRealMethod();
        }).when(worker).run(anyMap(),any(Path.class));
        doAnswer(i -> {
            String sql=i.getArgument(0);
            try { return i.callRealMethod(); }
            catch (DataAccessException e) {
                var f=new LinkedHashMap<String,Object>();
                f.put("table",sql.startsWith("INSERT INTO managed_import")?"managed_import":sql.startsWith("INSERT INTO security_audit")?"security_audit":"other");
                Throwable cause=e.getMostSpecificCause();
                if (cause instanceof SQLException s) { f.put("sqlState",s.getSQLState()); f.put("mysqlCode",s.getErrorCode()); f.put("constraintMessage",s.getMessage()); }
                f.put("transactionActive",TransactionSynchronizationManager.isActualTransactionActive());
                f.put("applicationFrames",Arrays.stream(e.getStackTrace()).filter(s->s.getClassName().startsWith("com.urbancommute.security.")).map(Object::toString).toList());
                failures.add(f); throw e;
            }
        }).when(jdbc).update(anyString(),any(Object[].class));
    }
    @AfterEach void releaseGate() { if(gate!=null) gate.release.countDown(); }
    @AfterAll void verifyRetainedFilesHaveCommittedMetadataAndAudit() throws Exception {
        noTemporaryFiles();
        var rows=jdbc.queryForList("SELECT id,created_by FROM managed_import");
        Set<String> committed=new HashSet<>();
        for(var row:rows) {
            String id=row.get("id").toString(); committed.add(id);
            assertThat(row.get("created_by")).isIn("race-admin-a","race-admin-b");
            assertThat(jdbc.queryForList("SELECT actor,outcome FROM security_audit WHERE action='UPLOAD' AND object_id=?",id))
                .containsExactly(Map.of("actor",row.get("created_by"),"outcome","SUCCESS"));
            try(var files=Files.list(PRIVATE.resolve("imports").resolve(id))) {
                assertThat(files.map(p->p.getFileName().toString()).toList()).containsExactly("input.csv");
            }
        }
        try(var dirs=Files.list(PRIVATE.resolve("imports"))) {
            assertThat(dirs.map(p->p.getFileName().toString()).collect(java.util.stream.Collectors.toSet())).isEqualTo(committed);
        }
        var state=new LinkedHashMap<String,Object>();state.put("committedImports",rows);
        state.put("matchingPrivateDirectories",committed.size());state.put("temporaryMultipartFiles",0);
        state.put("audit",jdbc.queryForList("SELECT actor,action,outcome,object_id,request_id FROM security_audit ORDER BY id"));
        state.put("temporaryFaultConstraintCount",jdbc.queryForObject("SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND constraint_name='race_test_no_upload_success'",Integer.class));
        assertThat(state.get("temporaryFaultConstraintCount")).isEqualTo(0);
        Files.writeString(EVIDENCE.resolve("final-state.json"),mapper.writerWithDefaultPrettyPrinter().writeValueAsString(state));
    }
    void event(String name,String actor) { var e=new LinkedHashMap<String,Object>();e.put("order",sequence.incrementAndGet());e.put("event",name);e.put("dynamicRequestActor",actor);if(request.get()!=null)e.put("requestId",RequestIdFilter.requestId(request.get()));events.add(e); }
    HttpClient client() { return HttpClient.newBuilder().cookieHandler(new CookieManager(null,CookiePolicy.ACCEPT_ALL)).connectTimeout(Duration.ofSeconds(5)).build(); }
    URI uri(String path) { return URI.create("http://127.0.0.1:"+port+path); }
    HttpResponse<String> get(HttpClient c,String path) throws Exception { return c.send(HttpRequest.newBuilder(uri(path)).timeout(Duration.ofSeconds(25)).GET().build(),HttpResponse.BodyHandlers.ofString()); }
    JsonNode token(HttpClient c) throws Exception { var r=get(c,"/api/v1/auth/csrf");assertThat(r.statusCode()).isEqualTo(200);return mapper.readTree(r.body()); }
    HttpResponse<String> post(HttpClient c,String path,String contentType,byte[] data) throws Exception {
        var t=token(c);return c.send(HttpRequest.newBuilder(uri(path)).timeout(Duration.ofSeconds(25)).header(t.path("headerName").asText(),t.path("token").asText()).header("Content-Type",contentType).POST(HttpRequest.BodyPublishers.ofByteArray(data)).build(),HttpResponse.BodyHandlers.ofString());
    }
    void login(HttpClient c,String user) throws Exception {
        var r=post(c,"/api/v1/auth/login","application/x-www-form-urlencoded",("username="+user+"&password="+URLEncoder.encode(password,StandardCharsets.UTF_8)).getBytes(StandardCharsets.UTF_8));
        assertThat(r.statusCode()).isEqualTo(200);assertThat(mapper.readTree(get(c,"/api/v1/auth/me").body()).path("username").asText()).isEqualTo(user);event("login_completed",user);
    }
    void logout(HttpClient c) throws Exception { assertThat(post(c,"/api/v1/auth/logout","application/json","{}".getBytes(StandardCharsets.UTF_8)).statusCode()).isEqualTo(200);event("logout_completed",null);assertThat(get(c,"/api/v1/auth/me").statusCode()).isEqualTo(401); }
    byte[] goodCsv() throws Exception { return (String.join("\n",Files.readAllLines(Path.of("../frontend/public/demo/alpha-synthetic.csv"),StandardCharsets.UTF_8).subList(0,3))+"\n").getBytes(StandardCharsets.UTF_8); }
    CompletableFuture<HttpResponse<String>> upload(HttpClient c,byte[] csv) throws Exception {
        String boundary="Race"+UUID.randomUUID();
        byte[] head=("--"+boundary+"\r\nContent-Disposition: form-data; name=\"file\"; filename=\"alpha-synthetic (1).csv\"\r\nContent-Type: text/csv\r\n\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] tail=("\r\n--"+boundary+"--\r\n").getBytes(StandardCharsets.UTF_8), body=new byte[head.length+csv.length+tail.length];
        System.arraycopy(head,0,body,0,head.length);System.arraycopy(csv,0,body,head.length,csv.length);System.arraycopy(tail,0,body,head.length+csv.length,tail.length);
        var t=token(c);
        return c.sendAsync(HttpRequest.newBuilder(uri("/api/v1/operations/uploads")).timeout(Duration.ofSeconds(30)).header(t.path("headerName").asText(),t.path("token").asText()).header("Content-Type","multipart/form-data; boundary="+boundary).header("X-Actor","spoofed-admin").POST(HttpRequest.BodyPublishers.ofByteArray(body)).build(),HttpResponse.BodyHandlers.ofString());
    }
    int count(String table) { return jdbc.queryForObject("SELECT COUNT(*) FROM "+table,Integer.class); }
    long directoryCount() throws Exception { try(var s=Files.list(PRIVATE.resolve("imports"))){return s.count();} }
    void noTemporaryFiles() throws Exception {
        long end=System.nanoTime()+TimeUnit.SECONDS.toNanos(3);
        while(true){try(var s=Files.list(PRIVATE.resolve("multipart"))){if(s.findAny().isEmpty())return;}if(System.nanoTime()>end)throw new AssertionError("multipart file leaked");Thread.sleep(10);}
    }
    void record(String label,HttpResponse<String> response) throws Exception {
        noTemporaryFiles();var data=new LinkedHashMap<String,Object>();data.put("case",label);data.put("httpStatus",response.statusCode());data.put("responseRequestId",response.headers().firstValue("X-Request-Id").orElse(""));data.put("events",new ArrayList<>(events));data.put("sqlFailures",new ArrayList<>(failures));
        data.put("imports",jdbc.queryForList("SELECT id,created_by FROM managed_import ORDER BY created_at"));
        data.put("audit",jdbc.queryForList("SELECT actor,action,outcome,object_id,request_id FROM security_audit WHERE request_id=?",response.headers().firstValue("X-Request-Id").orElse("")));
        data.put("privateDirectoryCount",directoryCount());data.put("multipartFiles",0);
        Files.writeString(EVIDENCE.resolve(String.format("%02d-%s.json",caseNumber.incrementAndGet(),label)),mapper.writerWithDefaultPrettyPrinter().writeValueAsString(data));
    }
    void assertSuccessfulOwner(HttpResponse<String> response,String user) throws Exception {
        assertThat(response.statusCode()).isEqualTo(200);String id=mapper.readTree(response.body()).path("id").asText();
        assertThat(jdbc.queryForObject("SELECT created_by FROM managed_import WHERE id=?",String.class,id)).isEqualTo(user);
        assertThat(jdbc.queryForList("SELECT actor,outcome FROM security_audit WHERE action='UPLOAD' AND object_id=?",id)).containsExactly(Map.of("actor",user,"outcome","SUCCESS"));
        Path directory=PRIVATE.resolve("imports").resolve(id);try(var s=Files.list(directory)){assertThat(s.map(p->p.getFileName().toString()).toList()).containsExactly("input.csv");}
        assertThat(Files.readAllBytes(directory.resolve("input.csv"))).isEqualTo(goodCsv());
    }
    @RepeatedTest(3) void inFlightUploadKeepsAuthorizedActorAcrossLogout() throws Exception {
        var c=client();login(c,"race-admin-a");gate=new Gate();int before=count("managed_import");
        var pending=upload(c,goodCsv());assertThat(gate.entered.await(10,TimeUnit.SECONDS)).isTrue();logout(c);
        gate.release.countDown();var r=pending.get(25,TimeUnit.SECONDS);record("inflight-logout",r);
        assertThat(gate.actorBefore).isEqualTo("race-admin-a");assertThat(gate.actorAfter).isNull();
        assertSuccessfulOwner(r,"race-admin-a");assertThat(count("managed_import")).isEqualTo(before+1);assertThat(failures).isEmpty();
    }
    @Test void completedUploadBeforeLogoutRemainsConsistent() throws Exception {
        var c=client();login(c,"race-admin-a");var r=upload(c,goodCsv()).get(25,TimeUnit.SECONDS);logout(c);record("completed-before-logout",r);assertSuccessfulOwner(r,"race-admin-a");
    }
    @Test void logoutAndReaderCannotAuthorizeNewUploads() throws Exception {
        var c=client();login(c,"race-admin-a");logout(c);int before=count("managed_import");long dirs=directoryCount();
        var denied=upload(c,goodCsv()).get(25,TimeUnit.SECONDS);record("after-logout-denied",denied);assertThat(denied.statusCode()).isEqualTo(401);
        var reader=client();login(reader,"race-reader");var readOnly=upload(reader,goodCsv()).get(25,TimeUnit.SECONDS);record("reader-denied",readOnly);assertThat(readOnly.statusCode()).isEqualTo(403);
        assertThat(entries.get()).isZero();assertThat(count("managed_import")).isEqualTo(before);assertThat(directoryCount()).isEqualTo(dirs);
    }
    @Test void reloginDoesNotReattributeTheInFlightRequest() throws Exception {
        var c=client();login(c,"race-admin-a");gate=new Gate();var pending=upload(c,goodCsv());assertThat(gate.entered.await(10,TimeUnit.SECONDS)).isTrue();logout(c);login(c,"race-admin-b");
        gate.release.countDown();var old=pending.get(25,TimeUnit.SECONDS);record("old-request-after-relogin",old);assertSuccessfulOwner(old,"race-admin-a");gate=null;
        var fresh=upload(c,goodCsv()).get(25,TimeUnit.SECONDS);record("new-request-after-relogin",fresh);assertSuccessfulOwner(fresh,"race-admin-b");
    }
    @Test void parserFailureDuringLogoutAuditsOriginalActorAndCleansFiles() throws Exception {
        var c=client();login(c,"race-admin-a");gate=new Gate();int before=count("managed_import");long dirs=directoryCount();
        var pending=upload(c,"a,b,c\n1,2\n".getBytes(StandardCharsets.UTF_8));assertThat(gate.entered.await(10,TimeUnit.SECONDS)).isTrue();logout(c);gate.release.countDown();var r=pending.get(25,TimeUnit.SECONDS);record("parser-failure-during-logout",r);
        assertThat(r.statusCode()).isEqualTo(422);assertThat(mapper.readTree(r.body()).path("code").asText()).isEqualTo("ADAPTER_REJECTED");
        assertThat(jdbc.queryForList("SELECT actor,outcome FROM security_audit WHERE request_id=?",r.headers().firstValue("X-Request-Id").orElseThrow())).containsExactly(Map.of("actor","race-admin-a","outcome","ADAPTER_REJECTED"));
        assertThat(count("managed_import")).isEqualTo(before);assertThat(directoryCount()).isEqualTo(dirs);assertThat(failures).isEmpty();
    }
    @Test void mandatorySuccessAuditFailureRollsBackMetadataAndCleansFiles() throws Exception {
        var c=client();login(c,"race-admin-a");gate=new Gate();int before=count("managed_import");long dirs=directoryCount();
        var pending=upload(c,goodCsv());assertThat(gate.entered.await(10,TimeUnit.SECONDS)).isTrue();
        String target=gate.directory.getFileName().toString();
        assertThat(target).matches("[0-9a-f-]{36}");
        // Scope fault to this new upload: existing SUCCESS audit records must remain valid.
        jdbc.execute("ALTER TABLE security_audit ADD CONSTRAINT race_test_no_upload_success CHECK (object_id<>'"+target+"' OR action<>'UPLOAD' OR outcome<>'SUCCESS')");
        try {
            logout(c);gate.release.countDown();var r=pending.get(25,TimeUnit.SECONDS);record("audit-constraint-rollback",r);
            assertThat(r.statusCode()).isEqualTo(503);assertThat(mapper.readTree(r.body()).path("code").asText()).isEqualTo("UPLOAD_FAILED");
            assertThat(count("managed_import")).isEqualTo(before);assertThat(directoryCount()).isEqualTo(dirs);
            assertThat(jdbc.queryForList("SELECT actor,outcome FROM security_audit WHERE request_id=?",r.headers().firstValue("X-Request-Id").orElseThrow())).containsExactly(Map.of("actor","race-admin-a","outcome","UPLOAD_FAILED"));
            assertThat(failures).anySatisfy(f->{assertThat(f.get("mysqlCode")).isEqualTo(3819);assertThat(f.get("transactionActive")).isEqualTo(true);});
        } finally {jdbc.execute("ALTER TABLE security_audit DROP CHECK race_test_no_upload_success");}
    }
}
