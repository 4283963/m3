package com.coldchain.alert.config;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Data
@Configuration
@ConfigurationProperties(prefix = "alert")
public class AlertConfig {

    private Webhook webhook = new Webhook();
    private String zonesConfigPath = "config/zones.json";
    private Log log = new Log();

    @Data
    public static class Webhook {
        private String driverUrlTemplate = "https://driver-app.coldchain.example.com/api/alert?truck_id={truck_id}";
        private String dispatcherUrl = "https://dispatcher.coldchain.example.com/api/alert";
        private int timeout = 5000;
        private int retryCount = 2;
    }

    @Data
    public static class Log {
        private String dir = "logs";
        private String level = "INFO";
    }
}
