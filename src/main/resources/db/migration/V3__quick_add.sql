ALTER TABLE sections ADD COLUMN section_number integer NOT NULL DEFAULT 1;
ALTER TABLE sections ADD COLUMN consent_required boolean NOT NULL DEFAULT false;
CREATE TABLE add_submission (
    id varchar(255) PRIMARY KEY,
    choices varchar(500) NOT NULL,
    results varchar(6000) NOT NULL
);
CREATE INDEX sections_quick_add_idx ON sections(term, course_id, section_number);
