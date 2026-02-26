-- Migration: Add Daily Sales Report tables
-- Date: 2026-02-24

CREATE TABLE IF NOT EXISTS office_daily_sales_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_date DATE NOT NULL,
    total_sales DECIMAL(12,2) DEFAULT 0,
    representative_name VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS office_daily_sales_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_id UUID REFERENCES office_daily_sales_reports(id) ON DELETE CASCADE,
    dealer_name VARCHAR(255) NOT NULL,
    order_qty VARCHAR(100),
    retailer_covered TEXT,
    payment VARCHAR(100),
    remark TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
