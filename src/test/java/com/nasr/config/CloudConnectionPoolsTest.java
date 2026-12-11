package com.nasr.config;

import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.jdbc.DataSourceProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig({CloudConnectionPools.class, CloudConnectionPoolsTest.Sessions.class})
@ActiveProfiles("cloud")
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:isolatedsessions;DB_CLOSE_DELAY=-1",
        "spring.datasource.hikari.connection-timeout=500",
        "spring.datasource.hikari.maximum-pool-size=1",
        "course.session-pool-size=1"
})
class CloudConnectionPoolsTest {
    @TestConfiguration
    @EnableConfigurationProperties(DataSourceProperties.class)
    @EnableJdbcHttpSession(cleanupCron = "-")
    static class Sessions {}

    @Autowired HikariDataSource applicationPool;
    @Autowired SessionRepository<? extends Session> sessions;
    @Autowired @org.springframework.session.jdbc.config.annotation.SpringSessionDataSource HikariDataSource sessionPool;

    @Test
    void canSaveReadAndInvalidateLoginWhileAllApplicationConnectionsAreBusy() throws Exception {
        new ResourceDatabasePopulator(new ClassPathResource(
                "org/springframework/session/jdbc/schema-h2.sql")).execute(applicationPool);
        assertThat(applicationPool.getMaximumPoolSize()).isEqualTo(1);
        assertThat(sessionPool.getConnectionTimeout()).isEqualTo(applicationPool.getConnectionTimeout());
        try (var busy = applicationPool.getConnection()) {
            assertThat(busy.isClosed()).isFalse();
            verifySessionLifecycle(sessions);
        }
    }

    @Test
    void sessionPoolInheritsRelaxedEnvironmentTimeout() {
        new org.springframework.boot.test.context.runner.ApplicationContextRunner()
                .withInitializer(context -> context.getEnvironment().setActiveProfiles("cloud"))
                .withInitializer(context -> context.getEnvironment().getPropertySources().addFirst(
                        new org.springframework.core.env.SystemEnvironmentPropertySource("test-env",
                                java.util.Map.of("SPRING_DATASOURCE_HIKARI_CONNECTIONTIMEOUT", "30000"))))
                .withPropertyValues("spring.datasource.url=jdbc:h2:mem:timeouttest")
                .withUserConfiguration(CloudConnectionPools.class, Sessions.class)
                .run(context -> {
                    assertThat(context.getBean("dataSource", HikariDataSource.class).getConnectionTimeout())
                            .isEqualTo(30000);
                    assertThat(context.getBean("sessionDataSource", HikariDataSource.class).getConnectionTimeout())
                            .isEqualTo(30000);
                });
    }

    private static <S extends Session> void verifySessionLifecycle(SessionRepository<S> repository) {
        S session = repository.createSession();
        session.setAttribute("student", "42");
        repository.save(session);
        assertThat((String) repository.findById(session.getId()).getAttribute("student")).isEqualTo("42");
        repository.deleteById(session.getId());
        assertThat(repository.findById(session.getId())).isNull();
    }
}
