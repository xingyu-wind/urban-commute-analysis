package com.urbancommute.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.IOException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

/** Current roles, account disablement and password changes take effect on existing sessions. */
final class AccountAccessFilter extends OncePerRequestFilter {
    final JdbcTemplate jdbc;final ObjectMapper mapper;
    AccountAccessFilter(JdbcTemplate jdbc,ObjectMapper mapper){this.jdbc=jdbc;this.mapper=mapper;}
    @Override protected void doFilterInternal(HttpServletRequest req,HttpServletResponse res,FilterChain chain)throws ServletException,IOException{
        var auth=SecurityContextHolder.getContext().getAuthentication();
        if(auth!=null&&auth.isAuthenticated()&&!(auth instanceof org.springframework.security.authentication.AnonymousAuthenticationToken)){
            java.util.List<java.util.Map<String,Object>> users;
            try{users=jdbc.queryForList("SELECT password_hash,role,enabled FROM app_user WHERE username=?",auth.getName());}
            catch(org.springframework.dao.DataAccessException e){SecurityConfig.error(mapper,req,res,503);return;}
            var session=req.getSession(false);Object stamp=session==null?null:session.getAttribute("account.passwordStamp");
            if(users.isEmpty()||!Boolean.TRUE.equals(users.getFirst().get("enabled"))||stamp!=null&&!stamp.equals(users.getFirst().get("password_hash"))){
                SecurityContextHolder.clearContext();if(session!=null)session.invalidate();SecurityConfig.error(mapper,req,res,401);return;
            }
            if(session!=null&&stamp==null)session.setAttribute("account.passwordStamp",users.getFirst().get("password_hash"));
            var current=UsernamePasswordAuthenticationToken.authenticated(auth.getPrincipal(),null,java.util.List.of(new SimpleGrantedAuthority("ROLE_"+users.getFirst().get("role"))));
            SecurityContextHolder.getContext().setAuthentication(current);
        }
        chain.doFilter(req,res);
    }
}
