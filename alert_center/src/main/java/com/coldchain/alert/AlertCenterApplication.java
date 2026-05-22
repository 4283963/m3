package com.coldchain.alert;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class AlertCenterApplication {
    public static void main(String[] args) {
        SpringApplication.run(AlertCenterApplication.class, args);
    }
}
