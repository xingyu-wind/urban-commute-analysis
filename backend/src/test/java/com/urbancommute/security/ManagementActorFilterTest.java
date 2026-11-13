package com.urbancommute.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContextHolder;
import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

class ManagementActorFilterTest {
    final Audit audit=mock(Audit.class);
    final ManagementActorFilter filter=new ManagementActorFilter(new ObjectMapper(),audit);
    @AfterEach void clear() { SecurityContextHolder.clearContext(); }
    MockHttpServletRequest request() {
        var req=new MockHttpServletRequest("POST","/api/v1/operations/uploads");
        req.setServletPath("/api/v1/operations/uploads");
        req.addHeader("X-Actor","spoofed-admin"); return req;
    }
    void authenticate(String name,String role) {
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(name,"unused",AuthorityUtils.createAuthorityList(role)));
    }
    @Test void admittedIdentitySurvivesContextMutationAndCannotBeSpoofed() throws Exception {
        var req=request(); authenticate("admin-a","ROLE_ADMIN");
        filter.doFilter(req,new MockHttpServletResponse(),(r,s)-> {
            SecurityContextHolder.getContext().setAuthentication(null);
            assertThat(ManagementActorFilter.require(req)).isEqualTo("admin-a");
            authenticate("admin-b","ROLE_ADMIN");
            assertThat(ManagementActorFilter.require(req)).isEqualTo("admin-a");
            assertThat(ManagementActorFilter.rejectionActor(req)).isEqualTo("admin-a");
        });
        verifyNoInteractions(audit);
    }
    @Test void identityLostBetweenAuthorizationAndAdmissionFailsClosed() throws Exception {
        var req=request(); var res=new MockHttpServletResponse();
        filter.doFilter(req,res,(r,s)->fail("Must not reach management code"));
        assertThat(res.getStatus()).isEqualTo(401);
        assertThatThrownBy(()->ManagementActorFilter.require(req)).isInstanceOf(OperationFailure.class);
        verify(audit).rejection("anonymous","AUTH_REQUIRED",req);
    }
    @Test void readerCannotCreateAnActorSnapshot() throws Exception {
        var req=request(); var res=new MockHttpServletResponse();authenticate("reader","ROLE_READER");
        filter.doFilter(req,res,(r,s)->fail("Must not reach management code"));
        assertThat(res.getStatus()).isEqualTo(403);
        assertThatThrownBy(()->ManagementActorFilter.require(req)).isInstanceOf(OperationFailure.class);
        verify(audit).rejection("reader","ACCESS_DENIED",req);
    }
}
