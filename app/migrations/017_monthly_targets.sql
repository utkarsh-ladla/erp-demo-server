-- Migration: Add Monthly Target Summary table for HR
-- Date: 2026-02-24

CREATE TABLE IF NOT EXISTS office_monthly_targets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    month_year VARCHAR(7) NOT NULL, -- Format YYYY-MM
    total_dealers_active INTEGER,
    total_quintal_sales DECIMAL(12,2),
    total_retailer_connected INTEGER,
    collection_status TEXT,
    target_achieved VARCHAR(10), -- Yes/No
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
