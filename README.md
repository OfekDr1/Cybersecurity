# Cybersecurity Labs & Project

## Contributors
* **Ofek Drori** – [@OfekDr1](https://github.com/OfekDr1)
* **David Voloshin** – [@dvolaid-oss](https://github.com/dvolaid-oss)

## Labs

| Lab | Description | Link |
| :--- | :--- | :--- |
| **Lab 1** | lab1 Cyber Threat Intelligence| [View Folder](https://github.com/OfekDr1/Cybersecurity/tree/main/Lab1) |
| **Lab 1a** | lab1a-mitre-soc | [View Folder](https://github.com/OfekDr1/Cybersecurity/tree/main/lab1a) |
| **Lab 2 - Anomaly detection** | lab2 Anomaly Detection | [View Folder](https://github.com/OfekDr1/Cybersecurity/tree/main/Lab%202-%20Anomaly%20detection) |
| **Lab 2a** | Lab 2a | [View Folder](https://github.com/OfekDr1/Cybersecurity/tree/main/lab2a) |
| **Lab 4 - LLM Agent Workflow** | lab4 LLM Agent Workflow | [View Folder](https://github.com/OfekDr1/Cybersecurity/tree/main/lab4%20LLM%20Agent%20Workflow) |
| **Lab 5 - Accelerated AI** | lab5 Accelerated AI | [View Folder](https://github.com/OfekDr1/Cybersecurity/tree/main/lab5%20Accelerated%20AI) |



Project
---
## Final Project: NetGuard AI WAF

**NetGuard AI WAF** is an explainable, AI-driven Layer-7 HTTP Web Application Firewall prototype developed as the course's final project. Instead of relying on static rules, it uses a GPU-trained **XGBoost** classifier with character-level TF-IDF features to distinguish **SQL Injection (SQLi)** and **Cross-Site Scripting (XSS)** attacks from benign web traffic.

* **Explainability & Threat Mapping:** Each flagged request is accompanied by token-level **SHAP** attributions and mapped to **MITRE ATT&CK** techniques.
* **Risk Triage & Human Oversight:** Operates in a strict **`DRY_RUN`** mode—logging, explaining, and prioritizing alerts by route sensitivity without performing automatic blocking.
* **Interactive Demo:** Includes a local Flask dashboard, a mixed-traffic simulator, and a vulnerable demo shop to test normal and attack scenarios end to end.

---
