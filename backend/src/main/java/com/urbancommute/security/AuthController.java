package com.urbancommute.security;

import java.security.Principal;
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class AuthController {
    private final DemoRegistration registration;
    private final com.fasterxml.jackson.databind.ObjectMapper mapper;
    public AuthController(DemoRegistration registration, com.fasterxml.jackson.databind.ObjectMapper mapper) {
        this.registration=registration; this.mapper=mapper;
    }
    @GetMapping("/api/v1/auth/registration") public Map<String, Boolean> registration() {
        return Map.of("enabled",registration.enabled());
    }
    @org.springframework.web.bind.annotation.PostMapping(value="/api/v1/auth/register", consumes="application/json")
    public org.springframework.http.ResponseEntity<?> register(jakarta.servlet.http.HttpServletRequest request) throws java.io.IOException {
        registration.admit(request);
        byte[] bytes=request.getInputStream().readNBytes(2049);
        if(bytes.length>2048) throw new OperationFailure(413,"REGISTRATION_TOO_LARGE");
        com.fasterxml.jackson.databind.JsonNode body;
        try(var parser=mapper.getFactory().createParser(bytes)) {
            parser.enable(com.fasterxml.jackson.core.JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
            body=mapper.readTree(parser);
            if(parser.nextToken()!=null) throw new OperationFailure(400,"INVALID_REGISTRATION_FIELDS");
        } catch(com.fasterxml.jackson.core.JacksonException e) { throw new OperationFailure(400,"INVALID_REGISTRATION_FIELDS"); }
        if(body==null || !body.isObject() || body.size()!=3 || !body.path("username").isTextual()
            || !body.path("password").isTextual() || !body.path("confirmPassword").isTextual())
            throw new OperationFailure(400,"INVALID_REGISTRATION_FIELDS");
        registration.register(body.get("username").textValue(),body.get("password").textValue(),body.get("confirmPassword").textValue(),request);
        return org.springframework.http.ResponseEntity.status(201).body(Map.of("registered",true));
    }

    @GetMapping("/api/v1/auth/csrf") public Map<String, String> csrf(CsrfToken token) {
        return Map.of("token", token.getToken(), "headerName", token.getHeaderName());
    }
    @GetMapping("/api/v1/auth/me") public Map<String, String> me(Principal principal) {
        Authentication auth = (Authentication) principal;
        return Map.of("username", auth.getName(), "role", auth.getAuthorities().iterator().next().getAuthority().replace("ROLE_", ""));
    }
}
