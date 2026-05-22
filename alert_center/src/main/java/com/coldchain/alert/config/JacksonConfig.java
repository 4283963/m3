package com.coldchain.alert.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import com.fasterxml.jackson.datatype.jsr310.deser.LocalDateTimeDeserializer;
import com.fasterxml.jackson.datatype.jsr310.ser.LocalDateTimeSerializer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoField;

@Configuration
public class JacksonConfig {

    private static final DateTimeFormatter FLEXIBLE_FORMATTER = new DateTimeFormatterBuilder()
            .append(DateTimeFormatter.ISO_LOCAL_DATE_TIME)
            .optionalStart()
            .appendFraction(ChronoField.MICRO_OF_SECOND, 0, 6, true)
            .optionalEnd()
            .optionalStart()
            .appendZoneOrOffsetId()
            .optionalEnd()
            .toFormatter();

    @Bean
    @Primary
    public ObjectMapper objectMapper() {
        ObjectMapper mapper = new ObjectMapper();

        JavaTimeModule module = new JavaTimeModule();

        module.addSerializer(LocalDateTime.class,
                new LocalDateTimeSerializer(DateTimeFormatter.ISO_LOCAL_DATE_TIME));

        module.addDeserializer(LocalDateTime.class,
                new FlexibleLocalDateTimeDeserializer());

        mapper.registerModule(module);
        mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

        return mapper;
    }

    public static class FlexibleLocalDateTimeDeserializer extends LocalDateTimeDeserializer {

        public FlexibleLocalDateTimeDeserializer() {
            super(FLEXIBLE_FORMATTER);
        }

        @Override
        protected LocalDateTime _fromString(String value, com.fasterxml.jackson.core.JsonParser p)
                throws java.io.IOException {
            try {
                return LocalDateTime.parse(value, FLEXIBLE_FORMATTER);
            } catch (DateTimeParseException e) {
                try {
                    String normalized = value.replace("Z", "");
                    if (normalized.contains(".")) {
                        normalized = normalized.substring(0, normalized.indexOf("."));
                    }
                    return LocalDateTime.parse(normalized, DateTimeFormatter.ISO_LOCAL_DATE_TIME);
                } catch (DateTimeParseException e2) {
                    throw new com.fasterxml.jackson.databind.exc.InvalidFormatException(
                            p,
                            String.format(
                                    "Cannot deserialize value of type `java.time.LocalDateTime` from String \"%s\": " +
                                            "Text '%s' could not be parsed",
                                    value, value
                            ),
                            value,
                            LocalDateTime.class
                    );
                }
            }
        }
    }
}
