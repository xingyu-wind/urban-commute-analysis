package com.urbancommute.security;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/operations/forecasts")
public class CityForecastController {
    private final CityForecasts service;
    public CityForecastController(CityForecasts service) { this.service=service; }
    @GetMapping public Object tasks(@RequestParam String cityId,@RequestParam String datasetId) { return service.tasks(cityId,datasetId); }
    @GetMapping("/check") public Object check(@RequestParam String cityId,@RequestParam String datasetId) { return service.check(cityId,datasetId); }
    @PostMapping public Object start(@RequestBody JsonNode body,HttpServletRequest req) { return service.start(body,req); }
    @PostMapping("/{id}/retry") public Object retry(@PathVariable String id,HttpServletRequest req) { return service.retry(id,req); }
}
