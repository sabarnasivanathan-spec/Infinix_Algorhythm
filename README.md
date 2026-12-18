# 🎓 ScholarBridge
### The Right Scholarship, The First Time.

**ScholarBridge** is a smart scholarship management platform designed to simplify how students discover, evaluate, apply for, and track scholarship opportunities.

It connects students with relevant scholarships through profile-based eligibility matching while providing administrators with a centralized platform to manage schemes and review applications.

---

## 🚀 Problem Statement

Students often miss scholarship opportunities due to:
- Lack of awareness about available scholarships.
- Eligibility criteria scattered across different sources.
- Confusion regarding qualification requirements.
- Missing documents and application deadlines.
- Lack of transparency in application status.

ScholarBridge aims to address these challenges through a unified scholarship management system.

## 💡 Our Solution

ScholarBridge provides a centralized platform that simplifies the scholarship application journey.

- **Personalized Profiles:** Students create and maintain a reusable profile.
- **Smart Eligibility Matching:** Matches student details against scholarship requirements.
- **Eligibility Insights:** Displays Eligible, Potentially Eligible, or Ineligible results with reasons.
- **Simplified Applications:** Uses saved profile information and documents.
- **Application Tracking:** Allows students to monitor application progress.
- **Admin Dashboard:** Enables administrators to manage scholarships and review applications.

## ✨ Key Features

### 👨‍🎓 Student Portal
- Student registration and login.
- Profile creation and management.
- Scholarship search and filtering.
- Profile-based eligibility checking.
- Scholarship recommendations.
- Application submission and management.
- Document uploads.
- Application status tracking.

### 🛡️ Admin Portal
- Manage scholarship schemes.
- Review submitted applications.
- Check submitted documents.
- Approve or reject applications.
- Request corrections when required.
- Monitor application records.

## 🔄 Application Workflow

1. Student registers on the platform.
2. Student completes their profile.
3. System evaluates eligibility against scholarship criteria.
4. Suitable scholarships are displayed.
5. Student submits an application with required documents.
6. Administrator reviews the application.
7. Final decision and application status are updated.

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | Streamlit |
| Backend | Python |
| Database | SQLite |
| Data Processing | Python |
| Document Storage | File System |

## 🏗️ System Architecture

```text
          STUDENT PORTAL       ADMIN PORTAL
                |                  |
                +--------+---------+
                         |
                  STREAMLIT UI
                         |
                  PYTHON LOGIC
                         |
             +-----------+-----------+
             |                       |
       ELIGIBILITY ENGINE       APPLICATION
                                MANAGEMENT
             |                       |
             +-----------+-----------+
                         |
                    SQLITE DB
                         |
                  DOCUMENT STORAGE
```

## ⚙️ Installation & Setup

### Prerequisites
- Python 3.10 or above
- pip package manager
- Git

### 1. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
```

### 2. Navigate to the Project Directory

```bash
cd ScholarBridge
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it:

**Windows**
```bash
venv\Scripts\activate
```

**Linux / macOS**
```bash
source venv/bin/activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Run the Application

```bash
streamlit run app.py
```

Open the local URL displayed in your terminal to access ScholarBridge.

*Note: Update the entry-point filename in this command if your main Streamlit file has a different name.*

## 🔐 Security & Reliability

ScholarBridge is designed with security-conscious application management in mind.

- Role-based access for students and administrators.
- Password protection and secure authentication.
- Controlled access to application information.
- Document validation.
- Application activity tracking.
- Rule-based eligibility evaluation for transparent results.

## 🔮 Future Enhancements

- Integration with official scholarship portals.
- Automated document verification.
- SMS and email notifications.
- Multilingual support.
- PostgreSQL integration for improved scalability.
- Real-time scholarship updates.

## 🎯 Project Objective

To make scholarship opportunities more accessible by simplifying discovery, eligibility assessment, application submission, and administrative review.

---

## 👥 Team

**Project:** ScholarBridge  
**Team Name:** AlgoRhythm  
**Institution:** Madras Institute of Technology
**Department:** Information Technology

---

### 🌟 ScholarBridge
**Bridging students to the opportunities they deserve.**
