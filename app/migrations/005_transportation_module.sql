-- Migration: Transportation & Logistics Module
-- Description: Creates tables for vehicles, trips, and trip expenses
-- Date: 2026-02-10

-- ============================================
-- 1. VEHICLES TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS vehicles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_number VARCHAR(50) UNIQUE NOT NULL,
    driver_name VARCHAR(255),
    vehicle_type VARCHAR(50), -- Truck, Tempo, Pickup
    status VARCHAR(20) DEFAULT 'active', -- active, inactive
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT check_vehicle_type CHECK (vehicle_type IN ('Truck', 'Tempo', 'Pickup')),
    CONSTRAINT check_vehicle_status CHECK (status IN ('active', 'inactive'))
);

CREATE INDEX IF NOT EXISTS idx_vehicles_number ON vehicles(vehicle_number);

-- ============================================
-- 2. TRIPS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS trips (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_number VARCHAR(50) UNIQUE NOT NULL,
    vehicle_id UUID NOT NULL REFERENCES vehicles(id),
    from_location TEXT NOT NULL,
    to_location TEXT NOT NULL,
    order_number VARCHAR(50), -- Reference to Sales Order or Stock Request
    quantity_loaded DECIMAL(10, 2),
    dispatch_date DATE NOT NULL,
    delivery_date DATE,
    status VARCHAR(20) DEFAULT 'created', -- created, in_transit, delivered, cancelled
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by UUID REFERENCES users(id),
    CONSTRAINT check_trip_status CHECK (status IN ('created', 'in_transit', 'delivered', 'cancelled'))
);

CREATE INDEX IF NOT EXISTS idx_trips_number ON trips(trip_number);
CREATE INDEX IF NOT EXISTS idx_trips_vehicle ON trips(vehicle_id);
CREATE INDEX IF NOT EXISTS idx_trips_status ON trips(status);
CREATE INDEX IF NOT EXISTS idx_trips_date ON trips(dispatch_date);

-- ============================================
-- 3. TRIP_EXPENSES TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS trip_expenses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    expense_type VARCHAR(50) NOT NULL, -- Fuel, Toll, Loading, Unloading, Other
    amount DECIMAL(12, 2) NOT NULL,
    date DATE NOT NULL,
    remarks TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by UUID REFERENCES users(id),
    CONSTRAINT check_expense_type CHECK (expense_type IN ('Fuel', 'Toll', 'Loading', 'Unloading', 'Other'))
);

CREATE INDEX IF NOT EXISTS idx_expenses_trip ON trip_expenses(trip_id);
CREATE INDEX IF NOT EXISTS idx_expenses_date ON trip_expenses(date);

-- ============================================
-- TRIGGERS FOR UPDATED_AT
-- ============================================
DROP TRIGGER IF EXISTS update_vehicles_updated_at ON vehicles;
CREATE TRIGGER update_vehicles_updated_at
    BEFORE UPDATE ON vehicles
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_trips_updated_at ON trips;
CREATE TRIGGER update_trips_updated_at
    BEFORE UPDATE ON trips
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- TRIP NUMBER SEQUENCE
-- ============================================
CREATE SEQUENCE IF NOT EXISTS trip_number_seq START 1;
