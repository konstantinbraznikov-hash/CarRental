PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS Brands(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS CarTypes(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS Cars(id INTEGER PRIMARY KEY, brand_id INTEGER NOT NULL REFERENCES Brands(id), type_id INTEGER NOT NULL REFERENCES CarTypes(id), model TEXT NOT NULL, year INTEGER NOT NULL CHECK(year BETWEEN 1990 AND 2100), plate TEXT NOT NULL UNIQUE, car_value REAL NOT NULL CHECK(car_value>0), base_rate REAL NOT NULL CHECK(base_rate>0));
CREATE TABLE IF NOT EXISTS Clients(id INTEGER PRIMARY KEY, full_name TEXT NOT NULL CHECK(length(trim(full_name))>0), phone TEXT NOT NULL UNIQUE CHECK(phone LIKE '+7%' AND length(phone)=12), address TEXT NOT NULL CHECK(length(trim(address))>0), reg_date TEXT NOT NULL CHECK(date(reg_date) IS NOT NULL));
CREATE TABLE IF NOT EXISTS Rentals(id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES Clients(id), car_id INTEGER NOT NULL REFERENCES Cars(id), issue_date TEXT NOT NULL CHECK(date(issue_date) IS NOT NULL), expected_date TEXT NOT NULL CHECK(date(expected_date) IS NOT NULL AND expected_date>issue_date AND julianday(expected_date)-julianday(issue_date)<=90), return_date TEXT CHECK(return_date IS NULL OR (date(return_date) IS NOT NULL AND return_date>=issue_date)), discount REAL NOT NULL CHECK(discount BETWEEN 0 AND 30), daily_rate REAL NOT NULL CHECK(daily_rate>0), term_coef REAL NOT NULL CHECK(term_coef BETWEEN 0.5 AND 2));
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_car ON Rentals(car_id) WHERE return_date IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_client ON Rentals(client_id) WHERE return_date IS NULL;
CREATE TABLE IF NOT EXISTS FineTypes(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, amount REAL NOT NULL CHECK(amount>0));
CREATE TABLE IF NOT EXISTS RentalFines(id INTEGER PRIMARY KEY, rental_id INTEGER NOT NULL REFERENCES Rentals(id) ON DELETE CASCADE, fine_type_id INTEGER NOT NULL REFERENCES FineTypes(id), amount REAL NOT NULL CHECK(amount>0), UNIQUE(rental_id,fine_type_id));
CREATE TABLE IF NOT EXISTS DiscountLevels(id INTEGER PRIMARY KEY, min_rentals INTEGER NOT NULL UNIQUE CHECK(min_rentals>=0), discount REAL NOT NULL CHECK(discount BETWEEN 0 AND 30));
CREATE TABLE IF NOT EXISTS TermRates(id INTEGER PRIMARY KEY, min_days INTEGER NOT NULL UNIQUE CHECK(min_days>=1), coef REAL NOT NULL CHECK(coef BETWEEN 0.5 AND 2));
CREATE TABLE IF NOT EXISTS AgeRates(id INTEGER PRIMARY KEY, min_age INTEGER NOT NULL UNIQUE CHECK(min_age>=0), coef REAL NOT NULL CHECK(coef BETWEEN 0.5 AND 2));
CREATE TABLE IF NOT EXISTS Users(id INTEGER PRIMARY KEY, login TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, salt TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','manager','client','director')), client_id INTEGER UNIQUE REFERENCES Clients(id) ON DELETE SET NULL, CHECK(role!='client' OR client_id IS NOT NULL));
