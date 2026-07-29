package com.nasr.event;

import com.nasr.model.RegistrationStatus;
import com.nasr.model.Section;
import com.nasr.model.User;
import lombok.Getter;
import org.springframework.context.ApplicationEvent;

@Getter
public class RegistrationEvent extends ApplicationEvent {

    private final RegistrationEventType eventType;
    private final User student;
    private final Section section;
    private final RegistrationStatus status;

    public RegistrationEvent(Object source, RegistrationEventType eventType,
                            User student, Section section, RegistrationStatus status) {
        super(source);
        this.eventType = eventType;
        this.student = student;
        this.section = section;
        this.status = status;
    }
}
