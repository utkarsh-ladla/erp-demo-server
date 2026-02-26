-- Migration: Telecaller Module
-- Date: 2026-02-11

-- Table for Lead Allocation
-- This table maps telecallers (users) to dealers/customers
CREATE TABLE IF NOT EXISTS telecaller_allocations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    telecaller_id UUID NOT NULL REFERENCES users(id),
    lead_type VARCHAR(20) NOT NULL CHECK (lead_type IN ('dealer', 'customer')),
    lead_id UUID NOT NULL, -- Reference to either dealer or customer UUID (can be polymorphic or handled by logic)
    allocated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    UNIQUE(telecaller_id, lead_type, lead_id)
);

-- Table for Call Interactions
CREATE TABLE IF NOT EXISTS telecaller_calls (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    telecaller_id UUID NOT NULL REFERENCES users(id),
    lead_type VARCHAR(20) NOT NULL CHECK (lead_type IN ('dealer', 'customer')),
    lead_id UUID NOT NULL,
    status VARCHAR(50) NOT NULL, -- Interested, Not Interested, Follow-up Required, Not Reachable
    remarks TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table for Follow-up Reminders
CREATE TABLE IF NOT EXISTS telecaller_followups (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    telecaller_id UUID NOT NULL REFERENCES users(id),
    lead_type VARCHAR(20) NOT NULL CHECK (lead_type IN ('dealer', 'customer')),
    lead_id UUID NOT NULL,
    followup_date DATE NOT NULL,
    followup_time TIME,
    reason TEXT,
    is_completed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create index for faster lookup of assigned leads
CREATE INDEX IF NOT EXISTS idx_telecaller_allocations_telecaller ON telecaller_allocations(telecaller_id);
CREATE INDEX IF NOT EXISTS idx_telecaller_calls_lead ON telecaller_calls(lead_id);
CREATE INDEX IF NOT EXISTS idx_telecaller_followups_telecaller ON telecaller_followups(telecaller_id, is_completed);

-- Trigger for updated_at in follow-ups
DROP TRIGGER IF EXISTS update_telecaller_followups_updated_at ON telecaller_followups;
CREATE TRIGGER update_telecaller_followups_updated_at BEFORE UPDATE ON telecaller_followups FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
