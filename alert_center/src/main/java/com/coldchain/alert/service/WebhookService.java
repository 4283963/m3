package com.coldchain.alert.service;

import com.coldchain.alert.config.AlertConfig;
import com.coldchain.alert.model.AlertMessage;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.*;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

import java.time.LocalDateTime;

@Slf4j
@Service
public class WebhookService {

    private final AlertConfig config;
    private final ObjectMapper objectMapper;
    private final RestClient restClient;

    public WebhookService(AlertConfig config, ObjectMapper objectMapper) {
        this.config = config;
        this.objectMapper = objectMapper;
        this.restClient = RestClient.builder()
                .defaultHeader(HttpHeaders.CONTENT_TYPE, MediaType.APPLICATION_JSON_VALUE)
                .build();
    }

    public boolean sendToDriver(AlertMessage alert) {
        String truckId = alert.getTruckId();
        String url = config.getWebhook().getDriverUrlTemplate().replace("{truck_id}", truckId);

        WebhookPayload payload = buildDriverPayload(alert);
        return sendWithRetry(url, payload, "driver", alert.getAlertId());
    }

    public boolean sendToDispatcher(AlertMessage alert) {
        String url = config.getWebhook().getDispatcherUrl();

        WebhookPayload payload = buildDispatcherPayload(alert);
        return sendWithRetry(url, payload, "dispatcher", alert.getAlertId());
    }

    private WebhookPayload buildDriverPayload(AlertMessage alert) {
        WebhookPayload payload = new WebhookPayload();
        payload.setTitle(buildDriverTitle(alert));
        payload.setBody(buildDriverMessage(alert));
        payload.setPriority(mapSeverity(alert.getSeverity()));
        payload.setAlertId(alert.getAlertId());
        payload.setTruckId(alert.getTruckId());
        payload.setZoneId(alert.getZoneId());
        payload.setSeverity(alert.getSeverity());
        payload.setTimestamp(alert.getTimestamp());
        payload.setTarget("DRIVER");
        payload.setHeatLeakageDetected(alert.isHeatLeakageDetected());

        if (alert.getAdjacentZoneAnalysis() != null && alert.getAdjacentZoneAnalysis().getProblematicAdjacentZones() != null) {
            payload.setHeatLeakageInfo(String.join(", ", alert.getAdjacentZoneAnalysis().getProblematicAdjacentZones()));
        }

        if (alert.getRecipients() != null && alert.getRecipients().getDriver() != null) {
            payload.setRecipientName(alert.getRecipients().getDriver().getName());
            payload.setRecipientPhone(alert.getRecipients().getDriver().getPhone());
        }

        return payload;
    }

    private WebhookPayload buildDispatcherPayload(AlertMessage alert) {
        WebhookPayload payload = new WebhookPayload();
        payload.setTitle(buildDispatcherTitle(alert));
        payload.setBody(buildDispatcherMessage(alert));
        payload.setPriority(mapSeverity(alert.getSeverity()));
        payload.setAlertId(alert.getAlertId());
        payload.setTruckId(alert.getTruckId());
        payload.setZoneId(alert.getZoneId());
        payload.setSeverity(alert.getSeverity());
        payload.setTimestamp(alert.getTimestamp());
        payload.setTarget("DISPATCHER");
        payload.setHeatLeakageDetected(alert.isHeatLeakageDetected());

        if (alert.getAdjacentZoneAnalysis() != null && alert.getAdjacentZoneAnalysis().getProblematicAdjacentZones() != null) {
            payload.setHeatLeakageInfo(String.join(", ", alert.getAdjacentZoneAnalysis().getProblematicAdjacentZones()));
        }

        if (alert.getRecipients() != null && alert.getRecipients().getDispatcher() != null) {
            payload.setRecipientName(alert.getRecipients().getDispatcher().getName());
            payload.setRecipientPhone(alert.getRecipients().getDispatcher().getPhone());
        }

        return payload;
    }

    private String buildDriverTitle(AlertMessage alert) {
        String emoji = getSeverityEmoji(alert.getSeverity());
        return String.format("%s 【温度预警】车辆 %s - %s",
                emoji, alert.getTruckId(), alert.getZoneName());
    }

    private String buildDriverMessage(AlertMessage alert) {
        StringBuilder sb = new StringBuilder();
        sb.append(String.format("师傅您好，您车辆%s的%s温度可能即将超标。\n\n",
                alert.getTruckId(), alert.getZoneName()));
        sb.append(String.format("当前温度: %.1f°C\n",
                alert.getCurrentTemperature() != null ? alert.getCurrentTemperature() : 0));

        if (alert.getPredictedTemperatureRange() != null) {
            sb.append(String.format("预测温度区间: %.1f°C ~ %.1f°C\n",
                    alert.getPredictedTemperatureRange().getMin() != null ? alert.getPredictedTemperatureRange().getMin() : 0,
                    alert.getPredictedTemperatureRange().getMax() != null ? alert.getPredictedTemperatureRange().getMax() : 0));
        }

        if (alert.getThreshold() != null) {
            sb.append(String.format("安全温度范围: %.1f°C ~ %.1f°C\n",
                    alert.getThreshold().getLower() != null ? alert.getThreshold().getLower() : 0,
                    alert.getThreshold().getUpper() != null ? alert.getThreshold().getUpper() : 0));
        }

        sb.append(String.format("\n预测窗口: 未来%d分钟\n",
                alert.getPredictionHorizonMinutes() != null ? alert.getPredictionHorizonMinutes() : 15));

        if (alert.isHeatLeakageDetected() && alert.getAdjacentZoneAnalysis() != null) {
            sb.append("\n⚠️ 注意：检测到可能是相邻温区漏热导致的温度异常！\n");
            AlertMessage.AdjacentZoneAnalysis analysis = alert.getAdjacentZoneAnalysis();
            if (analysis.getAdjacentZones() != null) {
                for (AlertMessage.AdjacentZoneInfo zone : analysis.getAdjacentZones()) {
                    if (zone.isHeatLeakageDetected()) {
                        sb.append(String.format("  - 相邻%s当前温度: %.1f°C (温差: %+.1f°C)\n",
                                zone.getZoneName(),
                                zone.getCurrentTemp() != null ? zone.getCurrentTemp() : 0,
                                zone.getTempDiff() != null ? zone.getTempDiff() : 0));
                    }
                }
            }
            sb.append("请检查相邻温区的隔板密封情况！\n");
        }

        sb.append("\n请及时检查制冷设备，确保货物安全。");

        return sb.toString();
    }

    private String buildDispatcherTitle(AlertMessage alert) {
        return String.format("【温度预警】%s %s %s",
                alert.getSeverity(), alert.getTruckId(), alert.getZoneName());
    }

    private String buildDispatcherMessage(AlertMessage alert) {
        StringBuilder sb = new StringBuilder();
        sb.append(String.format("预警级别: %s\n", alert.getSeverity()));
        sb.append(String.format("车辆编号: %s\n", alert.getTruckId()));
        sb.append(String.format("温区: %s (%s)\n", alert.getZoneName(), alert.getZoneId()));

        if (alert.getRecipients() != null) {
            if (alert.getRecipients().getDriver() != null) {
                sb.append(String.format("驾驶员: %s (%s)\n",
                        alert.getRecipients().getDriver().getName(),
                        alert.getRecipients().getDriver().getPhone()));
            }
        }

        sb.append(String.format("\n当前温度: %.1f°C\n",
                alert.getCurrentTemperature() != null ? alert.getCurrentTemperature() : 0));

        if (alert.getPredictedTemperatureRange() != null) {
            sb.append(String.format("预测温度: 最低 %.1f°C / 最高 %.1f°C / 平均 %.1f°C\n",
                    alert.getPredictedTemperatureRange().getMin() != null ? alert.getPredictedTemperatureRange().getMin() : 0,
                    alert.getPredictedTemperatureRange().getMax() != null ? alert.getPredictedTemperatureRange().getMax() : 0,
                    alert.getPredictedTemperatureRange().getMean() != null ? alert.getPredictedTemperatureRange().getMean() : 0));
        }

        if (alert.getThreshold() != null) {
            sb.append(String.format("安全范围: %.1f°C ~ %.1f°C\n",
                    alert.getThreshold().getLower() != null ? alert.getThreshold().getLower() : 0,
                    alert.getThreshold().getUpper() != null ? alert.getThreshold().getUpper() : 0));
        }

        if (alert.getExpectedExceedTimeIndex() != null) {
            sb.append(String.format("\n预计 %d 分钟内可能超出阈值\n", alert.getExpectedExceedTimeIndex()));
        }

        if (alert.isHeatLeakageDetected() && alert.getAdjacentZoneAnalysis() != null) {
            sb.append("\n🔴 疑似相邻温区漏热影响！\n");
            AlertMessage.AdjacentZoneAnalysis analysis = alert.getAdjacentZoneAnalysis();
            if (analysis.getAdjacentZones() != null) {
                for (AlertMessage.AdjacentZoneInfo zone : analysis.getAdjacentZones()) {
                    if (zone.isHeatLeakageDetected()) {
                        sb.append(String.format("  - 相邻%s: %.1f°C (温差: %+.1f°C)\n",
                                zone.getZoneName(),
                                zone.getCurrentTemp() != null ? zone.getCurrentTemp() : 0,
                                zone.getTempDiff() != null ? zone.getTempDiff() : 0));
                    }
                }
            }
            sb.append("建议：检查相邻温区隔板密封，考虑调整相邻温区温度设置。\n");
        }

        sb.append(String.format("\n预警生成时间: %s", alert.getTimestamp()));
        return sb.toString();
    }

    private String mapSeverity(String severity) {
        return switch (severity) {
            case "HIGH" -> "critical";
            case "MEDIUM" -> "high";
            default -> "normal";
        };
    }

    private String getSeverityEmoji(String severity) {
        return switch (severity) {
            case "HIGH" -> "🚨";
            case "MEDIUM" -> "⚠️";
            default -> "ℹ️";
        };
    }

    private boolean sendWithRetry(String url, WebhookPayload payload, String target, String alertId) {
        int retryCount = config.getWebhook().getRetryCount();
        int timeout = config.getWebhook().getTimeout();

        for (int attempt = 1; attempt <= retryCount; attempt++) {
            try {
                ResponseEntity<String> response = restClient.post()
                        .uri(url)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body(payload)
                        .retrieve()
                        .toEntity(String.class);

                if (response.getStatusCode().is2xxSuccessful()) {
                    log.info("Alert {} sent to {} successfully (attempt {})", alertId, target, attempt);
                    return true;
                } else {
                    log.warn("Alert {} send to {} failed with status: {} (attempt {})",
                            alertId, target, response.getStatusCode(), attempt);
                }
            } catch (Exception e) {
                log.warn("Alert {} send to {} failed: {} (attempt {}/{})",
                        alertId, target, e.getMessage(), attempt, retryCount);
            }

            if (attempt < retryCount) {
                try {
                    Thread.sleep(1000L * attempt);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        }

        log.error("Alert {} failed to send to {} after {} attempts", alertId, target, retryCount);
        return false;
    }

    public static class WebhookPayload {
        private String title;
        private String body;
        private String priority;
        private String alertId;
        private String truckId;
        private String zoneId;
        private String severity;
        private String timestamp;
        private String recipientName;
        private String recipientPhone;
        private String target;
        private boolean heatLeakageDetected;
        private String heatLeakageInfo;

        public String getTitle() { return title; }
        public void setTitle(String title) { this.title = title; }
        public String getBody() { return body; }
        public void setBody(String body) { this.body = body; }
        public String getPriority() { return priority; }
        public void setPriority(String priority) { this.priority = priority; }
        public String getAlertId() { return alertId; }
        public void setAlertId(String alertId) { this.alertId = alertId; }
        public String getTruckId() { return truckId; }
        public void setTruckId(String truckId) { this.truckId = truckId; }
        public String getZoneId() { return zoneId; }
        public void setZoneId(String zoneId) { this.zoneId = zoneId; }
        public String getSeverity() { return severity; }
        public void setSeverity(String severity) { this.severity = severity; }
        public String getTimestamp() { return timestamp; }
        public void setTimestamp(String timestamp) { this.timestamp = timestamp; }
        public String getRecipientName() { return recipientName; }
        public void setRecipientName(String recipientName) { this.recipientName = recipientName; }
        public String getRecipientPhone() { return recipientPhone; }
        public void setRecipientPhone(String recipientPhone) { this.recipientPhone = recipientPhone; }
        public String getTarget() { return target; }
        public void setTarget(String target) { this.target = target; }
        public boolean isHeatLeakageDetected() { return heatLeakageDetected; }
        public void setHeatLeakageDetected(boolean heatLeakageDetected) { this.heatLeakageDetected = heatLeakageDetected; }
        public String getHeatLeakageInfo() { return heatLeakageInfo; }
        public void setHeatLeakageInfo(String heatLeakageInfo) { this.heatLeakageInfo = heatLeakageInfo; }
    }
}
