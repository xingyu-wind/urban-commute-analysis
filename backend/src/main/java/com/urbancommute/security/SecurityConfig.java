package com.urbancommute.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.urbancommute.api.ApiResponse;
import com.urbancommute.api.ResponseMeta;
import com.urbancommute.web.RequestIdFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {
    // Keep this finite list in step with Controllers and contracts/openapi.yaml.
    // Wrong methods are rejected here, without invoking a Controller (legacy 405).
    private static final String[] PUBLIC_READ = {"/health", "/api/v1/cities",
        "/api/v1/traffic/summary", "/api/v1/traffic/series", "/api/v1/traffic/regions",
        "/api/v1/traffic/roads", "/api/v1/traffic/availability", "/api/v1/warehouse/metrics", "/api/v1/predictions",
        "/api/v1/reproduction/catalog", "/api/v1/reproduction/analysis", "/api/v1/reproduction/records", "/api/v1/reproduction/forecast", "/api/v1/reproduction/warehouse"};
    private static int rejectedStatus(HttpServletRequest req, boolean signedIn) {
        String path = req.getServletPath().isEmpty()
            ? req.getRequestURI().substring(req.getContextPath().length()) : req.getServletPath();
        if (java.util.Set.of(PUBLIC_READ).contains(path)) return 405;
        boolean protectedRoute = java.util.Set.of("/api/v1/auth/me", "/api/v1/auth/logout",
            "/api/v1/auth/login", "/api/v1/auth/csrf", "/api/v1/auth/register", "/api/v1/auth/registration", "/api/v1/operations/tasks",
            "/api/v1/operations/uploads").contains(path)
            || path.matches("/api/v1/operations/imports/[^/]+/(confirm|execute|retry)")
            || path.matches("/api/v1/operations/forecasts(/check|/[^/]+/retry)?")
            || path.startsWith("/api/v1/operations/reproduction/") || path.startsWith("/api/v1/account/") || path.startsWith("/api/v1/admin/");
        // Denial, not a forward to MVC: an unlisted future Controller cannot execute.
        return protectedRoute ? (signedIn ? 403 : 401) : 404;
    }
    @Bean PasswordEncoder passwordEncoder() { return new BCryptPasswordEncoder(12); }
    @Bean UserDetailsService users(JdbcTemplate jdbc) {
        return name -> jdbc.query("SELECT username,password_hash,role,enabled FROM app_user WHERE username=?", (rs, row) ->
                User.withUsername(rs.getString(1)).password(rs.getString(2)).roles(rs.getString(3))
                    .disabled(!rs.getBoolean(4)).build(), name).stream().findFirst()
                .orElseThrow(() -> new UsernameNotFoundException("Invalid credentials"));
    }
    public static void error(ObjectMapper mapper, HttpServletRequest req, HttpServletResponse res, int status) throws IOException {
        res.setStatus(status); res.setContentType("application/json");
        if (status == 405) res.setHeader("Allow", "GET, HEAD");
        String code = switch(status) { case 401 -> "UNAUTHORIZED"; case 404 -> "NOT_FOUND";
            case 405 -> "METHOD_NOT_ALLOWED"; case 503 -> "SERVICE_UNAVAILABLE"; default -> "FORBIDDEN"; };
        mapper.writeValue(res.getOutputStream(), new ApiResponse<>(code,
                switch(status) { case 401 -> "Authentication required"; case 404 -> "Route not found";
                    case 405 -> "Method not allowed"; case 503 -> "Service unavailable"; default -> "Access denied"; }, null,
                ResponseMeta.error(RequestIdFilter.requestId(req))));
    }
    @Bean SecurityFilterChain security(HttpSecurity http, ObjectMapper mapper, Audit audit, JdbcTemplate jdbc) throws Exception {
        var denied = (org.springframework.security.web.access.AccessDeniedHandler) (req, res, ex) -> {
            var auth = org.springframework.security.core.context.SecurityContextHolder.getContext().getAuthentication();
            boolean signedIn = auth != null && auth.isAuthenticated() && !(auth instanceof org.springframework.security.authentication.AnonymousAuthenticationToken);
            audit.rejection(signedIn ? auth.getName() : "anonymous", "ACCESS_DENIED", req);
            // A CSRF denial on an existing protected route remains 401/403.
            error(mapper, req, res, rejectedStatus(req, signedIn));
        };
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/v1/account/profile").authenticated()
                .requestMatchers(HttpMethod.PUT, "/api/v1/account/profile").authenticated()
                .requestMatchers(HttpMethod.POST, "/api/v1/account/password").authenticated()
                .requestMatchers(HttpMethod.GET, "/api/v1/account/avatar").authenticated()
                .requestMatchers(HttpMethod.POST, "/api/v1/account/avatar").authenticated()
                .requestMatchers(HttpMethod.GET, "/api/v1/admin/users").hasRole("ADMIN")
                .requestMatchers(HttpMethod.POST, "/api/v1/admin/users").hasRole("ADMIN")
                .requestMatchers(HttpMethod.DELETE, "/api/v1/admin/users/{id}").hasRole("ADMIN")
                .requestMatchers(HttpMethod.PATCH, "/api/v1/admin/users/{id}").hasRole("ADMIN")
                .requestMatchers(HttpMethod.GET, "/api/v1/operations/reproduction/tasks/{id}", "/api/v1/operations/reproduction/imports").hasAnyRole("ADMIN","READER")
                .requestMatchers(HttpMethod.POST, "/api/v1/operations/reproduction/import", "/api/v1/operations/reproduction/forecast", "/api/v1/operations/reproduction/tasks/{id}/retry", "/api/v1/operations/reproduction/records/{id}/revision").hasRole("ADMIN")
                .requestMatchers(HttpMethod.GET, PUBLIC_READ).permitAll()
                .requestMatchers(HttpMethod.HEAD, PUBLIC_READ).permitAll()
                .requestMatchers(HttpMethod.GET, "/api/v1/auth/csrf", "/api/v1/auth/registration").permitAll()
                .requestMatchers(HttpMethod.POST, "/api/v1/auth/login", "/api/v1/auth/register").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/v1/operations/tasks").hasAnyRole("ADMIN", "READER")
                .requestMatchers(HttpMethod.GET, "/api/v1/operations/forecasts", "/api/v1/operations/forecasts/check").hasAnyRole("ADMIN", "READER")
                .requestMatchers(HttpMethod.POST, "/api/v1/operations/forecasts", "/api/v1/operations/forecasts/{id}/retry").hasRole("ADMIN")
                .requestMatchers(HttpMethod.POST, "/api/v1/operations/uploads",
                    "/api/v1/operations/imports/{id}/confirm", "/api/v1/operations/imports/{id}/execute",
                    "/api/v1/operations/imports/{id}/retry").hasRole("ADMIN")
                .requestMatchers(HttpMethod.GET, "/api/v1/auth/me").authenticated()
                .requestMatchers(HttpMethod.POST, "/api/v1/auth/logout").authenticated()
                .anyRequest().denyAll())
            .requestCache(cache -> cache.disable())
            .exceptionHandling(e -> e.authenticationEntryPoint((req, res, ex) -> { audit.rejection("anonymous","AUTH_REQUIRED",req); error(mapper, req, res, rejectedStatus(req,false)); })
                    .accessDeniedHandler(denied))
            .csrf(csrf -> csrf.requireCsrfProtectionMatcher(req ->
                (req.getServletPath().startsWith("/api/v1/auth/") || req.getServletPath().startsWith("/api/v1/operations/") || req.getServletPath().startsWith("/api/v1/account/") || req.getServletPath().startsWith("/api/v1/admin/"))
                && !java.util.Set.of("GET", "HEAD", "OPTIONS", "TRACE").contains(req.getMethod())))
            .formLogin(form -> form.loginPage("/api/v1/auth/me").loginProcessingUrl("/api/v1/auth/login")
                .successHandler((req, res, auth) -> {
                    try { audit.record(auth.getName(), "LOGIN", null, "SUCCESS", req); }
                    catch (org.springframework.dao.DataAccessException e) {
                        new org.springframework.security.web.authentication.logout.SecurityContextLogoutHandler().logout(req,res,auth);
                        error(mapper,req,res,503); return;
                    }
                    res.setContentType("application/json"); mapper.writeValue(res.getOutputStream(), java.util.Map.of("authenticated", true));
                })
                .failureHandler((req, res, ex) -> {
                    // Never persist attacker-supplied usernames or credentials in audit.
                    audit.rejection("anonymous", "LOGIN_FAILED", req); error(mapper, req, res, 401);
                }))
            .logout(logout -> logout.logoutUrl("/api/v1/auth/logout").deleteCookies("JSESSIONID")
                .addLogoutHandler((req, res, auth) -> {
                    if (auth != null) try { audit.record(auth.getName(), "LOGOUT", null, "SUCCESS", req); }
                    catch (org.springframework.dao.DataAccessException e) {
                        org.slf4j.LoggerFactory.getLogger(SecurityConfig.class).warn("Logout audit unavailable; session invalidation continues");
                    }
                })
                .logoutSuccessHandler((req, res, auth) -> { res.setContentType("application/json"); res.getWriter().write("{\"authenticated\":false}"); }));
        http.addFilterAfter(new ManagementActorFilter(mapper,audit),
            org.springframework.security.web.access.intercept.AuthorizationFilter.class);
        http.addFilterAfter(new AccountAccessFilter(jdbc,mapper),org.springframework.security.web.context.SecurityContextHolderFilter.class);
        return http.build();
    }
}
