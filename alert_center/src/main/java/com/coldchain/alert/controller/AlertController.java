package com.coldchain.alert.controller;

import com.coldchain.alert.model.AlertMessage;
import com.coldchain.alert.service.AlertService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Slf4j
@RestController
@RequestMapping("/api/alerts")
public class AlertController {

    private final AlertService alertService;

    public AlertController(AlertService alertService) {
        this.alertService = alertService;
    }

    @PostMapping("/batch")
    public ResponseEntity<Map<String, Object>> receiveAlerts(@RequestBody Map<String, List<AlertMessage>> payload) {
        List<AlertMessage> alerts = payload.get("alerts");
        if (alerts == null || alerts.isEmpty()) {
            Map<String, Object> error = new HashMap<>();
            error.put("success", false);
            error.put("message", "No alerts provided");
            return ResponseEntity.badRequest().body(error);
        }

        log.info("Received batch of {} alerts", alerts.size());

        List<AlertMessage> processed = alertService.processAlerts(alerts);

        long deliveredCount = processed.stream()
                .filter(a -> a.isDeliveredToDriver() || a.isDeliveredToDispatcher())
                .count();

        Map<String, Object> response = new HashMap<>();
        response.put("success", true);
        response.put("received", alerts.size());
        response.put("processed", processed.size());
        response.put("delivered", deliveredCount);
        response.put("results", processed);

        return ResponseEntity.ok(response);
    }

    @PostMapping("/single")
    public ResponseEntity<AlertMessage> receiveSingleAlert(@RequestBody AlertMessage alert) {
        log.info("Received alert: {}", alert.getAlertId());

        AlertMessage processed = alertService.processSingleAlert(alert);

        return ResponseEntity.ok(processed);
    }

    @GetMapping("/{alertId}")
    public ResponseEntity<AlertMessage> getAlert(@PathVariable String alertId) {
        AlertMessage alert = alertService.getAlertById(alertId);
        if (alert == null) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok(alert);
    }

    @GetMapping("/recent")
    public ResponseEntity<List<AlertMessage>> getRecentAlerts(
            @RequestParam(defaultValue = "50") int limit) {
        List<AlertMessage> alerts = alertService.getRecentAlerts(limit);
        return ResponseEntity.ok(alerts);
    }

    @GetMapping("/severity/{severity}")
    public ResponseEntity<List<AlertMessage>> getAlertsBySeverity(@PathVariable String severity) {
        List<AlertMessage> alerts = alertService.getAlertsBySeverity(severity);
        return ResponseEntity.ok(alerts);
    }

    @GetMapping("/truck/{truckId}")
    public ResponseEntity<List<AlertMessage>> getAlertsByTruck(@PathVariable String truckId) {
        List<AlertMessage> alerts = alertService.getAlertsByTruck(truckId);
        return ResponseEntity.ok(alerts);
    }

    @GetMapping("/stats")
    public ResponseEntity<Map<String, Object>> getAlertStats() {
        Map<String, Object> stats = alertService.getAlertStats();
        return ResponseEntity.ok(stats);
    }

    @GetMapping("/health")
    public ResponseEntity<Map<String, String>> health() {
        Map<String, String> health = new HashMap<>();
        health.put("status", "UP");
        health.put("service", "alert-center");
        return ResponseEntity.ok(health);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, Object>> handleException(Exception e) {
        log.error("Unhandled exception: {}", e.getMessage(), e);
        Map<String, Object> error = new HashMap<>();
        error.put("success", false);
        error.put("error", e.getMessage());
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(error);
    }
}
