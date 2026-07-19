# Unified Scheduler Spec

## Purpose
Defines the cross-platform background scheduling requirements for OpenWiki (`openwiki-py`) to support both macOS launchd (with repeating wake repeat rules) and Linux crontab.

## Requirements

### Requirement: OS-Specific Ingestion Scheduling
The system SHALL dynamically detect the host operating system. On macOS (`darwin`), the background scheduler SHALL use the native `launchd` agent system, and on Linux/Unix, it SHALL use the native user `crontab`.

#### Scenario: macOS Launchd Installation
- **WHEN** a background schedule is installed on a macOS host
- **THEN** the system SHALL create and boot a launchd plist configuration at `~/Library/LaunchAgents/com.openwiki.ingestion.plist` pointing to the python CLI runtime

#### Scenario: Linux Crontab Installation
- **WHEN** a background schedule is installed on a Linux host
- **THEN** the system SHALL append or update a line with a `# OPENWIKI CRON JOB` tag in the user's crontab

### Requirement: macOS Ingestion Power Management
The system SHALL support computer wake/sleep management on macOS using the `pmset` tool, synchronizing the power wakeup event with the active ingestion schedules.

#### Scenario: pmset Schedule Setup
- **WHEN** a schedule is successfully loaded or resumed on macOS
- **THEN** the system SHALL execute `pmset` with administrator privileges via AppleScript to register a repeating wake event scheduled for 2 minutes before ingestion starts
