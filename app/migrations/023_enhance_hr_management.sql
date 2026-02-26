-- Migration: Enhance HR Management
-- Date: 2026-02-16

-- Add photo_path to Employees
ALTER TABLE office_employees ADD COLUMN IF NOT EXISTS photo_path VARCHAR(500);

-- Enhance Attendance table
ALTER TABLE office_attendance ADD COLUMN IF NOT EXISTS check_in TIMESTAMP;
ALTER TABLE office_attendance ADD COLUMN IF NOT EXISTS check_out TIMESTAMP;
ALTER TABLE office_attendance ADD COLUMN IF NOT EXISTS is_half_day BOOLEAN DEFAULT FALSE;

-- Update status check for attendance
ALTER TABLE office_attendance DROP CONSTRAINT IF EXISTS chk_office_attendance_status;
ALTER TABLE office_attendance ADD CONSTRAINT chk_office_attendance_status CHECK (status IN ('Present', 'Absent', 'Half Day'));

-- Add salary slip specific fields to salary records
ALTER TABLE office_salary_records ADD COLUMN IF NOT EXISTS half_days INTEGER DEFAULT 0;
ALTER TABLE office_salary_records ADD COLUMN IF NOT EXISTS leaves_taken INTEGER DEFAULT 0;
ALTER TABLE office_salary_records ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'Generated';
