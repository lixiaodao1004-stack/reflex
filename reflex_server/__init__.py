"""Reflex application server (Tier 2).

Layered monolith, mirroring the Spring Boot design:

    controllers/   API layer: REST endpoints, login checks (JwtFilter -> security/)
    services/      business rules, statistics, comparisons
    repositories/  the only classes that read or write the database
    models.py      ORM entities for the 6 tables of the ER diagram
"""
