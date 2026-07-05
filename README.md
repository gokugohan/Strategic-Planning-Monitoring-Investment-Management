# SPIMIS — Strategic Planning and Investment Management Information System

The **Strategic Planning and Investment Management Information System (SPIMIS)** is a comprehensive enterprise platform developed for the Ministry of Planning and Strategic Investment (MPIE) in Timor-Leste. 

## 📖 Overview

SPIMIS is designed to unify the lifecycle of national development projects—from high-level strategic planning down to granular budget allocation, execution tracking, and performance monitoring. By consolidating previously siloed workflows and data sources, SPIMIS empowers government ministries with data-driven decision-making, operational transparency, and stringent accountability.

## 🚀 Core Modules

1. **Strategic Planning & Frameworks**
   Define and track hierarchical goals aligning with Sustainable Development Goals (SDGs), the National Strategic Development Plan (PEDN), and institutional programs.
   
2. **Project Proposals & Workflows**
   A robust engine for submitting, reviewing, and approving capital investment projects (PIP). Features a multi-state workflow (Draft → Submitted → Under Review → Approved / Rejected / Revision Requested).

3. **Budget & Financial Management**
   Manage funding sources (e.g., Infrastructure Fund), establish budget ceilings per ministry, and allocate funds directly to approved projects. Includes tracking for expenditures and execution rates.

4. **Monitoring & Evaluation (M&E)**
   Define KPIs and track quantifiable indicators linked to projects and strategic outcomes. Collect periodic actuals to measure impact and progress in real-time.

5. **Role-Based Access Control (RBAC)**
   Enterprise-grade authorization ensuring users can only interact with data pertinent to their role (e.g., Line Ministry Planners, National Directors, Reviewers, System Administrators).

6. **Security & Auditability**
   Every action in the system is immutably recorded in a comprehensive Audit Log. Data integrity is maintained via a global "Soft Delete" system and Recycle Bin, preventing accidental loss of critical institutional data.

## 🏗️ Architecture Stack

SPIMIS uses a decoupled frontend-backend architecture:

- **Frontend**: Next.js (TypeScript) providing a highly responsive, modern single-page dashboard experience. Styled with custom Bootstrap and tailored aesthetics.
- **Backend**: Python-based Django and Django Rest Framework (DRF) serving REST APIs.
- **Database**: PostgreSQL (with PostGIS for future geospatial mapping).
- **Caching & Storage**: Redis for high-performance caching, and MinIO for S3-compatible document/attachment storage.
- **Infrastructure**: Fully Dockerized for seamless local development and production deployments.

## 💻 Getting Started

All application source code resides in the `/app` directory.

Please refer to the [Application Developer Guide (`app/README.md`)](./app/README.md) for step-by-step instructions on setting up the local development environment, starting the Docker services, and seeding the database with demo data.

## 📄 Documentation

Authoritative specifications, product requirements, and system diagrams are located in the root folder (e.g., `SPIMIS-Unified-Spec.md`).
