# Discord Invite Tracking Bot

## Overview

A comprehensive Discord bot built with Python and discord.py that provides invite tracking, giveaway management, staff administration, and server management tools. The bot features intelligent invite analytics, automated giveaway systems with red-themed UI, form-based giveaway creation, proper entry tracking, and real-time moderation logging to help Discord server administrators manage their communities effectively.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Backend Architecture
- **Language**: Python 3.x with discord.py framework
- **Architecture Pattern**: Event-driven bot with modular cog-based design
- **Bot Framework**: Discord.py with full intents for comprehensive server monitoring
- **Database Layer**: Custom SQLite wrapper with threading synchronization
- **Deployment**: Flask keep-alive server for continuous hosting on platforms like Replit

### Core Design Decisions

**Event-Driven Invite Tracking**: The bot maintains an invite cache that compares Discord invite statistics before and after member joins to accurately attribute invitations. This approach handles complex scenarios like fake invites, member leaves, and rejoins while maintaining data integrity.

**Unified Cog System**: All functionality is organized into a single comprehensive cog that handles invite tracking, giveaways, staff management, and server administration. This centralized approach simplifies maintenance and ensures consistent behavior across features.

**Thread-Safe Database Operations**: The Database class uses threading locks to prevent race conditions during concurrent SQLite operations, ensuring data consistency during high-activity periods when multiple events occur simultaneously.

**Slash Command Interface**: Modern Discord slash commands provide the primary user interface with organized command groups for different functional areas (invites, giveaways, staff tools, server administration).

**Enhanced Giveaway System**: Form-based giveaway creation using Discord modals with red-themed UI matching user specifications. Features proper entry tracking with database storage, enter/leave functionality with visual feedback, automated winner selection with congratulatory messages, and integration with server ticket channels for prize claims.

### Database Schema
- **user_invites**: Composite key (user_id, guild_id) tracking total invites, left invites, fake invites, bonus invites, and claimed invites per guild
- **invite_codes**: Primary key (code, guild_id) storing invite metadata including inviter information, usage statistics, and creation timestamps
- **invite_relationships**: Relationship tracking between inviters and invited users with join timestamps for accurate attribution
- **giveaways**: Giveaway lifecycle management including prize, host, winner count, timing, and status tracking
- **giveaway_entries**: Individual giveaway participation tracking with unique constraint preventing duplicate entries
- **guild_settings**: Per-guild configuration for welcome channels, staff logs, and moderation logging channels

### Background Processing
The bot implements Discord.py's task system for automated operations including giveaway monitoring, invite cache maintenance, and periodic data synchronization without blocking user interactions.

## External Dependencies

### Core Dependencies
- **discord.py**: Primary Discord API library for bot functionality
- **Flask**: Lightweight web server for keep-alive endpoint
- **sqlite3**: Built-in Python SQLite database interface

### Discord API Integration
- **Full Intents**: Requires privileged intents for member tracking and invite monitoring
- **Slash Commands**: Modern Discord application command interface
- **Event Handlers**: Real-time processing of guild events (joins, leaves, invites)

### Environment Configuration
- **DISCORD_TOKEN**: Bot authentication token stored as environment variable
- **Database File**: Local SQLite database file for persistent data storage

### Hosting Requirements
- **Keep-Alive Server**: Flask server on port 5000 for continuous deployment monitoring
- **Threading Support**: Multi-threaded environment for concurrent database operations