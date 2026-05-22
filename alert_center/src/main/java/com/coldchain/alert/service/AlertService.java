package com.coldchain.alert.service;

import com.coldchain.alert.model.AlertMessage;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Slf4j
@Service
public class AlertService {

    private final WebhookService webhookService;
    private final Map<String, AlertMessage> alertStore = new ConcurrentHashMap<>();
    private final List<AlertMessage> recentAlerts = new ArrayList<>();
    private static final int MAX_RECENT_ALERTS = 1000;

    public AlertService(WebhookService webhookService) {
        this.webhookService = webhookService;
    }

    public List<AlertMessage> processAlerts(List<AlertMessage> alerts) {
        List<AlertMessage> processed = new ArrayList<>();

        for (AlertMessage alert : alerts) {
            try {
                AlertMessage result = processSingleAlert(alert);
                processed.add(result);
            } catch (Exception e) {
                log.error("Failed to process alert {}: {}", alert.getAlertId(), e.getMessage(), e);
            }
        }

        return processed;
    }

    public AlertMessage processSingleAlert(AlertMessage alert) {
        log.info("Processing alert: {} - {} ({})",
                alert.getAlertId(), alert.getZoneName(), alert.getSeverity());

        boolean driverDelivered = webhookService.sendToDriver(alert);
        boolean dispatcherDelivered = webhookService.sendToDispatcher(alert);

        alert.setDeliveredToDriver(driverDelivered);
        alert.setDeliveredToDispatcher(dispatcherDelivered);
        alert.setProcessedAt(LocalDateTime.now());

        alertStore.put(alert.getAlertId(), alert);
        addRecentAlert(alert);

        log.info("Alert {} processed - Driver: {}, Dispatcher: {}",
                alert.getAlertId(),
                driverDelivered ? "DELIVERED" : "FAILED",
                dispatcherDelivered ? "DELIVERED" : "FAILED");

        return alert;
    }

    private synchronized void addRecentAlert(AlertMessage alert) {
        recentAlerts.add(0, alert);
        if (recentAlerts.size() > MAX_RECENT_ALERTS) {
            recentAlerts.remove(recentAlerts.size() - 1);
        }
    }

    public AlertMessage getAlertById(String alertId) {
        return alertStore.get(alertId);
    }

    public List<AlertMessage> getRecentAlerts(int limit) {
        int count = Math.min(limit, recentAlerts.size());
        return new ArrayList<>(recentAlerts.subList(0, count));
    }

    public List<AlertMessage> getAlertsBySeverity(String severity) {
        return recentAlerts.stream()
                .filter(a -> severity.equalsIgnoreCase(a.getSeverity()))
                .toList();
    }

    public List<AlertMessage> getAlertsByTruck(String truckId) {
        return recentAlerts.stream()
                .filter(a -> truckId.equals(a.getTruckId()))
                .toList();
    }

    public Map<String, Object> getAlertStats() {
        Map<String, Object> stats = new ConcurrentHashMap<>();
        stats.put("totalProcessed", alertStore.size());
        stats.put("recentCount", recentAlerts.size());

        long highCount = recentAlerts.stream()
                .filter(a -> "HIGH".equals(a.getSeverity()))
                .count();
        long mediumCount = recentAlerts.stream()
                .filter(a -> "MEDIUM".equals(a.getSeverity()))
                .count();
        long lowCount = recentAlerts.stream()
                .filter(a -> "LOW".equals(a.getSeverity()))
                .count();

        stats.put("highSeverityCount", highCount);
        stats.put("mediumSeverityCount", mediumCount);
        stats.put("lowSeverityCount", lowCount);

        return stats;
    }
}
