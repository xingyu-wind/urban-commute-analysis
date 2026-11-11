package com.urbancommute.security;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;

/** Insert-only local demonstration registration using the existing identity store. */
@Service
public class DemoRegistration {
    private final boolean enabled;
    private final JdbcTemplate jdbc;
    private final PasswordEncoder encoder;
    private final Audit audit;
    private final TransactionTemplate tx;
    private long window;
    private int attempts;
    public DemoRegistration(@Value("${commute.demo-registration.enabled:false}") boolean enabled,
            JdbcTemplate jdbc, PasswordEncoder encoder, Audit audit, PlatformTransactionManager manager) {
        this.enabled=enabled; this.jdbc=jdbc; this.encoder=encoder; this.audit=audit;
        this.tx=new TransactionTemplate(manager);
    }
    public boolean enabled() { return enabled; }
    // Bounded memory, shared across sessions; cheap rejection before BCrypt/DB work.
    public synchronized void admit(HttpServletRequest request) {
        if (!enabled) throw new OperationFailure(403,"REGISTRATION_DISABLED");
        long now=System.nanoTime();
        if(now-window>60_000_000_000L) { window=now; attempts=0; }
        if(++attempts>60) throw new OperationFailure(429,"REGISTRATION_RATE_LIMIT");
        var session=request.getSession();
        synchronized(session) {
            Long previous=(Long)session.getAttribute("registrationAttempt");
            if(previous!=null && now-previous<1_000_000_000L) throw new OperationFailure(429,"REGISTRATION_RATE_LIMIT");
            session.setAttribute("registrationAttempt",now);
        }
    }
    public static boolean validPassword(String password) {
        return password!=null && password.length()>=16 && password.length()<=72
            && password.getBytes(java.nio.charset.StandardCharsets.UTF_8).length<=72;
    }
    public void register(String username, String password, String confirmation, HttpServletRequest request) {
        if(username==null || !username.matches("[a-zA-Z0-9_-]{3,64}")) throw new OperationFailure(400,"INVALID_USERNAME");
        if(!validPassword(password)) throw new OperationFailure(400,"INVALID_PASSWORD");
        if(!password.equals(confirmation)) throw new OperationFailure(400,"PASSWORD_MISMATCH");
        String hash=encoder.encode(password);
        try {
            tx.executeWithoutResult(s -> {
                jdbc.update("INSERT INTO app_user(username,password_hash,role) VALUES(?,?,'ADMIN')",username,hash);
                audit.record(username,"REGISTER",null,"SUCCESS",request);
            });
        } catch(org.springframework.dao.DuplicateKeyException e) { throw new OperationFailure(409,"USERNAME_EXISTS"); }
    }
}
