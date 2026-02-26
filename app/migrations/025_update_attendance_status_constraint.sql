-- Migration: Update Attendance Status Constraint
-- Date: 2026-02-16

-- The original constraint and the enhancement in 023 only allowed Present, Absent, Half Day.
-- We need to add 'Leave' and 'Holiday' to support all statuses used in the frontend and salary calculations.

ALTER TABLE office_attendance DROP CONSTRAINT IF EXISTS chk_office_attendance_status;
ALTER TABLE office_attendance ADD CONSTRAINT chk_office_attendance_status CHECK (status IN ('Present', 'Absent', 'Half Day', 'Leave', 'Holiday'));
