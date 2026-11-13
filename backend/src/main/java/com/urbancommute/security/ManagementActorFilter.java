package com.urbancommute.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

/** Runs AFTER route authorization. Admission freezes identity, not the mutable session context.
 * Logout prevents later admissions; it does not cancel an already admitted operation.
 */
public final class ManagementActorFilter extends OncePerRequestFilter {
    private static final String ATTRIBUTE = ManagementActorFilter.class.getName() + ".actor";
    private record Actor(String name) { }
    private final ObjectMapper mapper;
    private final Audit audit;

    ManagementActorFilter(ObjectMapper mapper, Audit audit) { this.mapper=mapper; this.audit=audit; }

    static String require(HttpServletRequest request) {
        if (request.getAttribute(ATTRIBUTE) instanceof Actor actor) return actor.name();
        throw new OperationFailure(401,"UNAUTHORIZED");
    }

    /** Only for rejected requests (e.g. multipart limits before controller invocation). */
    public static String rejectionActor(HttpServletRequest request) {
        if (request.getAttribute(ATTRIBUTE) instanceof Actor actor) return actor.name();
        String name=request.getRemoteUser();
        return name==null ? "anonymous" : name;
    }

    @Override protected boolean shouldNotFilter(HttpServletRequest request) {
        return !"POST".equals(request.getMethod()) || !request.getServletPath().startsWith("/api/v1/operations/");
    }

    @Override protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
            throws ServletException, IOException {
        // Read the authentication reference ONCE. Logout may clear the shared context at any time.
        var auth=SecurityContextHolder.getContext().getAuthentication();
        boolean authenticated=auth!=null && auth.isAuthenticated() && !(auth instanceof AnonymousAuthenticationToken);
        String name=authenticated ? auth.getName() : null;
        if (name==null || name.isBlank()) {
            audit.rejection("anonymous","AUTH_REQUIRED",req);
            SecurityConfig.error(mapper,req,res,401); return;
        }
        if (auth.getAuthorities().stream().noneMatch(a -> a.getAuthority().equals("ROLE_ADMIN"))) {
            audit.rejection(name,"ACCESS_DENIED",req);
            SecurityConfig.error(mapper,req,res,403); return;
        }
        req.setAttribute(ATTRIBUTE,new Actor(name));
        chain.doFilter(req,res);
    }
}
