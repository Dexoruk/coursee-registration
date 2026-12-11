package com.nasr.service;

import com.nasr.model.RegistrationWindow;
import com.nasr.repository.WindowRepository;
import org.junit.jupiter.api.Test;
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.CountDownLatch;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

class OpeningWindowCacheTest {
    @Test
    void cachesReadsAndInvalidatesAfterRegistrarChange() {
        WindowRepository repo = mock(WindowRepository.class);
        Instant first = Instant.parse("2026-12-01T10:00:00Z");
        Instant second = first.plusSeconds(60);
        when(repo.findById(1)).thenReturn(Optional.of(new RegistrationWindow(1, first.getEpochSecond())))
                .thenReturn(Optional.of(new RegistrationWindow(1, second.getEpochSecond())));
        OpeningWindow window = new OpeningWindow("", repo);
        for (int i = 0; i < 10000; i++) assertThat(window.getOpensAt()).isEqualTo(first);
        verify(repo, times(1)).findById(1);
        window.schedule(second);
        assertThat(window.getOpensAt()).isEqualTo(second);
        verify(repo, times(2)).findById(1);
    }

    @Test
    void concurrentColdRequestsUseOneDatabaseRead() throws Exception {
        WindowRepository repo = mock(WindowRepository.class);
        when(repo.findById(1)).thenAnswer(invocation -> {
            Thread.sleep(50);
            return Optional.empty();
        });
        OpeningWindow window = new OpeningWindow("2026-12-01T10:00:00Z", repo);
        var start = new CountDownLatch(1);
        try (var executor = Executors.newFixedThreadPool(32)) {
            for (int i = 0; i < 32; i++) executor.submit(() -> { start.await(); return window.getOpensAt(); });
            start.countDown();
            executor.shutdown();
            assertThat(executor.awaitTermination(5, TimeUnit.SECONDS)).isTrue();
        }
        verify(repo, times(1)).findById(1);
    }

    @Test
    void observesAnotherPodsChangeAfterExpiry() throws Exception {
        WindowRepository repo = mock(WindowRepository.class);
        Instant first = Instant.parse("2026-12-01T10:00:00Z");
        when(repo.findById(1)).thenReturn(Optional.empty())
                .thenReturn(Optional.of(new RegistrationWindow(1, first.plusSeconds(60).getEpochSecond())));
        OpeningWindow window = new OpeningWindow(first.toString(), repo);
        assertThat(window.getOpensAt()).isEqualTo(first);
        Thread.sleep(1100);
        assertThat(window.getOpensAt()).isEqualTo(first.plusSeconds(60));
    }
}
