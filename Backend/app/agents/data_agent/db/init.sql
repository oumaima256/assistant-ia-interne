CREATE TABLE departments (
    department_id INTEGER PRIMARY KEY,
    department_name TEXT NOT NULL
);

INSERT INTO departments VALUES
(1, 'Informatique'),
(2, 'Ressources Humaines'),
(3, 'Finance'),
(4, 'Marketing'),
(5, 'Production');

CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    employee_name TEXT NOT NULL,
    department_id INTEGER REFERENCES departments(department_id),
    role TEXT
);

INSERT INTO employees VALUES
(1, 'Sami Ben Ali', 1, 'Agent support'),
(2, 'Nour Trabelsi', 2, 'Employe'),
(3, 'Karim Gharbi', 1, 'Agent support'),
(4, 'Salma Jaziri', 3, 'Employe'),
(5, 'Yassine Kadri', 4, 'Manager');

CREATE TABLE ticket_categories (
    category_id INTEGER PRIMARY KEY,
    category_name TEXT NOT NULL
);

INSERT INTO ticket_categories VALUES
(1, 'Acces / Login'),
(2, 'Materiel'),
(3, 'Logiciel'),
(4, 'Reseau'),
(5, 'RH / Administratif');

CREATE TABLE tickets (
    ticket_id INTEGER PRIMARY KEY,
    created_date DATE NOT NULL,
    requester_id INTEGER REFERENCES employees(employee_id),
    assigned_to_id INTEGER REFERENCES employees(employee_id),
    department_id INTEGER REFERENCES departments(department_id),
    category_id INTEGER REFERENCES ticket_categories(category_id),
    subject TEXT NOT NULL,
    description TEXT,
    status TEXT,
    resolution_time_hours DECIMAL(5,1),
    satisfaction_score INTEGER
);

INSERT INTO tickets VALUES
(1, '2025-04-02', 4, 1, 3, 1, 'Connexion VPN impossible', 'L''employee ne parvient pas a se connecter au VPN depuis son domicile. Message d''erreur : certificat invalide.', 'Resolu', 2.5, 5),
(2, '2025-04-10', 2, 3, 2, 3, 'Erreur export Excel', 'Erreur lors de l''export d''un fichier Excel volumineux.', 'Resolu', 6.0, 4),
(3, '2025-05-05', 5, 1, 4, 4, 'Lenteur reseau Marketing', 'Ralentissements reseau constates dans le departement Marketing.', 'En cours', NULL, NULL),
(4, '2025-05-18', 4, 2, 2, 5, 'MAJ attestation de travail', 'Demande de mise a jour de l''attestation de travail.', 'Ferme', 1.0, 5),
(5, '2025-06-01', 2, 3, 3, 2, 'Ecran defectueux', 'Ecran de bureau presentant des lignes verticales.', 'Ouvert', NULL, NULL),
(6, '2025-06-12', 5, 1, 4, 1, 'Acces refuse dossier partage', 'Acces refuse a un dossier partage sur le reseau.', 'Resolu', 3.0, 3);