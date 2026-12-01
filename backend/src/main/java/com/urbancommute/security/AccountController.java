package com.urbancommute.security;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.servlet.http.HttpServletRequest;
import java.security.Principal;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.*;

@RestController
public class AccountController {
    final JdbcTemplate jdbc;final PasswordEncoder encoder;final Audit audit;final TransactionTemplate tx;
    public AccountController(JdbcTemplate jdbc,PasswordEncoder encoder,Audit audit,PlatformTransactionManager manager){this.jdbc=jdbc;this.encoder=encoder;this.audit=audit;tx=new TransactionTemplate(manager);}
    @GetMapping("/api/v1/account/profile") Object profile(Principal p){return jdbc.queryForMap("SELECT username,role,display_name displayName,avatar,enabled,introduction,(avatar_data IS NOT NULL) hasAvatar FROM app_user WHERE username=?",p.getName());}
    @PutMapping("/api/v1/account/profile") Object profile(Principal p,@RequestBody JsonNode body,HttpServletRequest req){String name=body.path("displayName").asText().trim(),avatar=body.path("avatar").asText(),introduction=body.path("introduction").asText("");if(name.length()>80||introduction.length()>500||!Set.of("blue","green","orange","purple").contains(avatar))throw new OperationFailure(400,"INVALID_PROFILE");tx.executeWithoutResult(s->{jdbc.update("UPDATE app_user SET display_name=?,avatar=?,introduction=? WHERE username=?",name,avatar,introduction,p.getName());audit.record(p.getName(),"PROFILE_UPDATE",p.getName(),"SUCCESS",req);});return profile(p);}
    @PostMapping("/api/v1/account/avatar") Object avatar(Principal p,@RequestParam("file") org.springframework.web.multipart.MultipartFile file,HttpServletRequest req) throws java.io.IOException {
        if(file.isEmpty()||file.getSize()>131072||!Set.of("image/png","image/jpeg").contains(file.getContentType()))throw new OperationFailure(400,"INVALID_AVATAR");
        try(var input=javax.imageio.ImageIO.createImageInputStream(file.getInputStream())) {
            var readers=javax.imageio.ImageIO.getImageReaders(input);if(!readers.hasNext())throw new OperationFailure(400,"INVALID_AVATAR");var reader=readers.next();
            try{if(!Set.of("png","jpeg","jpg").contains(reader.getFormatName().toLowerCase(java.util.Locale.ROOT)))throw new OperationFailure(400,"INVALID_AVATAR");reader.setInput(input);if(reader.getWidth(0)>512||reader.getHeight(0)>512||reader.getWidth(0)<1||reader.getHeight(0)<1)throw new OperationFailure(400,"INVALID_AVATAR");
                var image=reader.read(0);var output=new java.io.ByteArrayOutputStream();javax.imageio.ImageIO.write(image,"png",output);byte[] data=output.toByteArray();
                tx.executeWithoutResult(s->{jdbc.update("UPDATE app_user SET avatar_data=?,avatar_mime='image/png' WHERE username=?",data,p.getName());audit.record(p.getName(),"AVATAR_UPDATE",p.getName(),"SUCCESS",req);});
            }finally{reader.dispose();}
        }return Map.of("updated",true);
    }
    @GetMapping("/api/v1/account/avatar") org.springframework.http.ResponseEntity<byte[]> avatar(Principal p){var rows=jdbc.queryForList("SELECT avatar_data FROM app_user WHERE username=?",p.getName());byte[] data=(byte[])rows.getFirst().get("avatar_data");if(data==null)throw new OperationFailure(404,"AVATAR_NOT_FOUND");return org.springframework.http.ResponseEntity.ok().header("Cache-Control","no-store").contentType(org.springframework.http.MediaType.IMAGE_PNG).body(data);}
    @PostMapping("/api/v1/account/password") Object password(Principal p,@RequestBody JsonNode body,HttpServletRequest req){String old=body.path("currentPassword").asText(),next=body.path("newPassword").asText();if(next.length()<12||next.length()>72)throw new OperationFailure(400,"PASSWORD_LENGTH_12_72");String stored=jdbc.queryForObject("SELECT password_hash FROM app_user WHERE username=?",String.class,p.getName());if(!encoder.matches(old,stored))throw new OperationFailure(403,"INVALID_CURRENT_PASSWORD");tx.executeWithoutResult(s->{jdbc.update("UPDATE app_user SET password_hash=? WHERE username=?",encoder.encode(next),p.getName());audit.record(p.getName(),"PASSWORD_UPDATE",p.getName(),"SUCCESS",req);});return Map.of("updated",true);}
    @GetMapping("/api/v1/admin/users") Object users(@RequestParam(defaultValue="") String q,@RequestParam(defaultValue="1") int page){if(page<1||page>100000||q.length()>64)throw new OperationFailure(400,"INVALID_PAGE");String search="%"+q+"%";return Map.of("items",jdbc.queryForList("SELECT username id,username,display_name displayName,avatar,role,enabled FROM app_user WHERE username LIKE ? ORDER BY username LIMIT 20 OFFSET ?",search,(page-1)*20),"total",jdbc.queryForObject("SELECT COUNT(*) FROM app_user WHERE username LIKE ?",Long.class,search),"page",page,"pageSize",20);}
    @PostMapping("/api/v1/admin/users") Object create(@RequestBody JsonNode body,Principal p,HttpServletRequest req){String name=body.path("username").asText(),password=body.path("password").asText(),role=body.path("role").asText();if(!name.matches("[A-Za-z][A-Za-z0-9_-]{2,63}")||password.length()<12||password.length()>72||!Set.of("ADMIN","READER").contains(role))throw new OperationFailure(400,"INVALID_USER");try{tx.executeWithoutResult(s->{jdbc.update("INSERT INTO app_user(username,password_hash,role) VALUES(?,?,?)",name,encoder.encode(password),role);audit.record(p.getName(),"USER_CREATE",name,"SUCCESS",req);});}catch(org.springframework.dao.DuplicateKeyException e){throw new OperationFailure(409,"USERNAME_EXISTS");}return Map.of("created",true);}
    @DeleteMapping("/api/v1/admin/users/{id}") Object remove(@PathVariable String id,Principal p,HttpServletRequest req){var node=com.fasterxml.jackson.databind.node.JsonNodeFactory.instance.objectNode().put("role","READER").put("enabled",false);return user(id,node,p,req);}
    @PatchMapping("/api/v1/admin/users/{id}") Object user(@PathVariable String id,@RequestBody JsonNode body,Principal p,HttpServletRequest req){String role=body.path("role").asText();boolean enabled=body.path("enabled").asBoolean();if(!Set.of("ADMIN","READER").contains(role)||!body.path("enabled").isBoolean())throw new OperationFailure(400,"INVALID_USER");
        tx.executeWithoutResult(s->{var admins=jdbc.queryForList("SELECT username FROM app_user WHERE role='ADMIN' AND enabled=TRUE FOR UPDATE");var users=jdbc.queryForList("SELECT role,enabled FROM app_user WHERE username=? FOR UPDATE",id);if(users.isEmpty())throw new OperationFailure(404,"USER_NOT_FOUND");if(admins.stream().anyMatch(u->id.equals(u.get("username")))&&admins.size()==1&&(!enabled||!role.equals("ADMIN")))throw new OperationFailure(409,"LAST_ADMIN_REQUIRED");if(id.equals(p.getName())&&(!enabled||!role.equals("ADMIN")))throw new OperationFailure(409,"SELF_ROLE_CHANGE");jdbc.update("UPDATE app_user SET role=?,enabled=? WHERE username=?",role,enabled,id);audit.record(p.getName(),"USER_UPDATE",id,"SUCCESS",req);});return Map.of("updated",true);}
}
