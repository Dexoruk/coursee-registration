package com.nasr.config;

import javax.sql.DataSource;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.*;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;

@Configuration
@Profile("!cloud & !test")
public class LocalEngineeringCatalog {
  @Bean
  ApplicationRunner loadEngineeringCatalog(DataSource dataSource) {
    return args ->
        new ResourceDatabasePopulator(
                new ClassPathResource("db/migration/V4__engineering_catalog.sql"))
            .execute(dataSource);
  }
}
