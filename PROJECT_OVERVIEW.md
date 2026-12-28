# Project Overview — AI SOC Simulator

## 1. Introduction

AI SOC Simulator is an open-source cybersecurity training platform designed to simulate the workflow of a Security Operations Center (SOC).

It combines controlled attack simulation, AI-assisted scenario execution, local detection, optional Wazuh SIEM integration, and analyst performance evaluation in one standalone application.

The goal is to provide a practical environment where users can experience the complete SOC investigation process without needing an enterprise security operations environment.

## 2. The Problem

Learning cybersecurity and SOC analysis often involves disconnected tools and theoretical exercises.

Learners may understand security concepts but struggle to:
- Recognise suspicious activity in SIEM alerts.
- Investigate security events.
- Correlate multiple alerts into one incident.
- Identify attack techniques.
- Determine the scope and impact of an incident.
- Recommend appropriate containment and remediation.
- Explain their investigation clearly.

Traditional labs can also require complicated infrastructure, preconfigured virtual machines, and expensive training platforms.

## 3. The Solution

AI SOC Simulator provides a local application that detects the activity of its own exercises. It can also connect to a user's existing Wazuh installation.

It creates controlled security exercises in which AI agents act as simulated adversaries, while the user acts as the SOC analyst.

The application coordinates the exercise, monitors telemetry, presents relevant alerts, and evaluates the user's investigation.

## 4. How the Product Works

### Stage 1 — Environment Connection

The user opens the application. Local telemetry needs no preparation.

Connecting an existing Wazuh deployment is optional. If the user does, the application verifies:
- Wazuh Manager API connectivity.
- Wazuh Indexer API connectivity.
- Authentication.
- TLS configuration.
- Wazuh version compatibility.
- Required permissions.

The application does not install, configure, or manage Wazuh.

### Stage 2 — Scenario Selection

The user selects a training scenario.

Example scenarios:
- Suspicious Linux authentication activity.
- Repeated failed login attempts.
- Suspicious privilege escalation indicators.
- Unexpected system configuration changes.
- Suspicious process execution.
- File integrity monitoring alerts.
- Unusual network connection activity.

Each scenario defines its objectives, permitted actions, expected evidence, duration, and evaluation criteria.

### Stage 3 — AI Simulation

AI agents act as controlled adversaries.

The AI does not receive unrestricted access to the operating system.

Instead, it proposes actions from a predefined catalogue. A safety controller validates each proposed action before execution.

The simulation engine executes approved actions through restricted local execution adapters.

### Stage 4 — Detection

A scenario with native activity uses one of two sources.

**Local telemetry:** while the exercise runs, the application watches for the activity with a small set of fixed, read-only rules. Its alerts are labelled as local telemetry and never as Wazuh alerts.

**Wazuh telemetry:** the target Linux endpoint must already have a properly configured Wazuh agent.

Wazuh collects the activity and produces its own alerts.

The application retrieves alerts from Wazuh and associates relevant events with the active exercise.

Synthetic telemetry may also be used for exercises that do not require real endpoint activity. Synthetic records must always be labelled as synthetic.

### Stage 5 — SOC Investigation

The user switches to analyst mode.

The dashboard presents:
- Incoming security alerts.
- Alert severity.
- Rule information.
- Timestamps.
- Affected endpoint.
- Relevant event details.
- Scenario objectives.
- Investigation workspace.

The user investigates the incident and records findings.

### Stage 6 — Evaluation

When the exercise ends, the evaluation engine compares the user's investigation with the scenario's ground truth.

It evaluates:
- Threat identification.
- Evidence collection.
- Event correlation.
- Attack understanding.
- Impact assessment.
- Investigation completeness.
- Response recommendations.
- Reporting quality.

The system produces a score and detailed feedback.

## 5. Main Product Components

### A. SOC Dashboard

The central analyst interface for viewing alerts, investigating incidents, and monitoring active exercises.

### B. Simulation Engine

Controls scenario execution, action scheduling, execution limits, cancellation, and cleanup.

### C. AI Agent System

Provides AI-assisted scenario planning and controlled action proposals.

### D. Telemetry

Detects the activity of an exercise locally, or connects to the user's Wazuh Manager and Indexer APIs to retrieve alerts and relevant security information.

### E. Investigation Workspace

Allows users to record observations, connect evidence, identify attack techniques, and document conclusions.

### F. Evaluation Engine

Uses deterministic criteria to assess the analyst's investigation against scenario ground truth.

### G. Scenario Library

Stores built-in and future community-created training scenarios.

## 6. Intended Users

- Cybersecurity students.
- Aspiring SOC analysts.
- Junior SOC analysts.
- Security researchers.
- Cybersecurity instructors.
- Independent cybersecurity learners.

## 7. Product Goals

1. Make practical SOC training accessible on a local machine.
2. Work without extra servers, and integrate with real Wazuh deployments.
3. Simulate controlled adversarial behaviour.
4. Give analysts realistic investigation experience.
5. Evaluate investigations objectively.
6. Support multiple AI providers.
7. Provide an extensible scenario system.
8. Remain open-source and easy to install.

## 8. What the Product Is Not

AI SOC Simulator is not:
- A replacement for Wazuh.
- A Wazuh installation or administration tool.
- A general-purpose penetration-testing framework.
- An unrestricted autonomous hacking agent.
- A malware execution environment.
- A production incident-response platform.
- A platform for attacking public systems.

## 9. Initial Platform

The first release targets Linux desktops, with Fedora as an initial development and testing environment.

The application should be designed so that other Linux distributions can be supported later.

## 10. MVP Definition

The first usable release must allow a user to:

1. Launch the standalone application.
2. Use local telemetry, or configure an existing Wazuh connection.
3. Test the connection.
4. View actual Wazuh alerts.
5. Select a built-in scenario.
6. Start and stop a controlled exercise.
7. Execute approved local simulation actions.
8. Correlate relevant alerts with the exercise.
9. Investigate alerts.
10. Submit an investigation.
11. Receive a score and evaluation report.

The MVP should prioritise reliability and safety over the number of AI agents or scenarios.