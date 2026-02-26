-- Migration: Add Dealer Tracking table for HR
-- Date: 2026-02-23

CREATE TABLE IF NOT EXISTS office_dealer_tracking (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_name VARCHAR(255) NOT NULL,
    area VARCHAR(255),
    mobile VARCHAR(20),
    opening_order TEXT,
    current_stock TEXT,
    payment_status VARCHAR(100),
    retailer_coverage TEXT,
    feedback TEXT,
    next_visit_date DATE,
    representative_name VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
