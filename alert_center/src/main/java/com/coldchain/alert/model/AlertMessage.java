package com.coldchain.alert.model;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;

import java.time.LocalDateTime;
import java.util.List;

@Data
@JsonIgnoreProperties(ignoreUnknown = true)
public class AlertMessage {

    @JsonProperty("alert_id")
    private String alertId;

    @JsonProperty("zone_id")
    private String zoneId;

    @JsonProperty("zone_name")
    private String zoneName;

    @JsonProperty("truck_id")
    private String truckId;

    @JsonProperty("severity")
    private String severity;

    @JsonProperty("alert_type")
    private String alertType;

    @JsonProperty("message")
    private String message;

    @JsonProperty("current_temperature")
    private Double currentTemperature;

    @JsonProperty("predicted_temperature_range")
    private TemperatureRange predictedTemperatureRange;

    @JsonProperty("threshold")
    private Threshold threshold;

    @JsonProperty("prediction_horizon_minutes")
    private Integer predictionHorizonMinutes;

    @JsonProperty("expected_exceed_time_index")
    private Integer expectedExceedTimeIndex;

    @JsonProperty("timestamp")
    private String timestamp;

    @JsonProperty("heat_leakage_detected")
    private boolean heatLeakageDetected = false;

    @JsonProperty("adjacent_zone_analysis")
    private AdjacentZoneAnalysis adjacentZoneAnalysis;

    @JsonProperty("recipients")
    private Recipients recipients;

    private boolean deliveredToDriver = false;
    private boolean deliveredToDispatcher = false;
    private LocalDateTime processedAt;

    @Data
    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class TemperatureRange {
        @JsonProperty("min")
        private Double min;
        @JsonProperty("max")
        private Double max;
        @JsonProperty("mean")
        private Double mean;
    }

    @Data
    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class Threshold {
        @JsonProperty("lower")
        private Double lower;
        @JsonProperty("upper")
        private Double upper;
        @JsonProperty("warning_lower")
        private Double warningLower;
        @JsonProperty("warning_upper")
        private Double warningUpper;
    }

    @Data
    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class Recipients {
        @JsonProperty("driver")
        private Person driver;
        @JsonProperty("dispatcher")
        private Person dispatcher;
    }

    @Data
    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class Person {
        @JsonProperty("id")
        private String id;
        @JsonProperty("name")
        private String name;
        @JsonProperty("phone")
        private String phone;
    }

    @Data
    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class AdjacentZoneAnalysis {
        @JsonProperty("has_adjacent_data")
        private boolean hasAdjacentData;

        @JsonProperty("adjacent_zones")
        private List<AdjacentZoneInfo> adjacentZones;

        @JsonProperty("heat_leakage_detected")
        private boolean heatLeakageDetected;

        @JsonProperty("problematic_adjacent_zones")
        private List<String> problematicAdjacentZones;
    }

    @Data
    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class AdjacentZoneInfo {
        @JsonProperty("zone_id")
        private String zoneId;

        @JsonProperty("zone_name")
        private String zoneName;

        @JsonProperty("current_temp")
        private Double currentTemp;

        @JsonProperty("temp_diff")
        private Double tempDiff;

        @JsonProperty("heat_leakage_detected")
        private boolean heatLeakageDetected;
    }
}
