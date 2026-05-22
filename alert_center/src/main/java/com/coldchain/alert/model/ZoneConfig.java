package com.coldchain.alert.model;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;

@Data
@JsonIgnoreProperties(ignoreUnknown = true)
public class ZoneConfig {

    @JsonProperty("zone_id")
    private String zoneId;

    @JsonProperty("zone_name")
    private String zoneName;

    @JsonProperty("truck_id")
    private String truckId;

    @JsonProperty("temperature_lower")
    private double temperatureLower;

    @JsonProperty("temperature_upper")
    private double temperatureUpper;

    @JsonProperty("warning_lower")
    private double warningLower;

    @JsonProperty("warning_upper")
    private double warningUpper;

    @JsonProperty("driver_id")
    private String driverId;

    @JsonProperty("driver_name")
    private String driverName;

    @JsonProperty("driver_phone")
    private String driverPhone;

    @JsonProperty("dispatcher_id")
    private String dispatcherId;

    @JsonProperty("dispatcher_name")
    private String dispatcherName;

    @JsonProperty("dispatcher_phone")
    private String dispatcherPhone;
}
