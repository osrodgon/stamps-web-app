# Stamps Web App - Product Context

## Why This App Exists

The Stamps Web App is a full-stack philatelic collection management application designed to help stamp collectors organize, catalog, and manage their collections in a modern, user-friendly interface. The application addresses the need for collectors to have a centralized digital platform to track their physical stamp collections, complete with detailed metadata, images, and collection status.

## Core Goals

### Primary Objectives

1. **Collection Management**: Provide a comprehensive platform for cataloging and organizing stamp collections with detailed metadata including country of origin, year, condition, type, and other philatelic attributes.

2. **User-Friendly Interface**: Create an intuitive web interface that makes it easy for collectors of all technical skill levels to manage their collections without requiring extensive training.

3. **Data Integrity**: Ensure accurate and consistent data management through proper validation, authentication, and database relationships.

4. **Scalability**: Build a system that can handle growing collections and multiple users while maintaining performance.

### Key Features

- **User Authentication**: Secure login system with JWT tokens and API key authentication
- **Collection Management**: Create, organize, and manage multiple stamp collections
- **Stamp Cataloging**: Detailed stamp entry with comprehensive metadata fields
- **Image Management**: Upload and manage images of stamps in the collection
- **Search and Filter**: Advanced search capabilities to find specific stamps or collections
- **Multi-language Support**: English and Spanish language support for broader accessibility
- **API Integration**: RESTful API for potential mobile app or third-party integrations

### Target Users

- Individual stamp collectors with personal collections
- Philatelic clubs and organizations
- Stamp dealers and auction houses
- Museums and educational institutions with stamp collections

### Technical Vision

The application follows modern web development practices with a clean separation between frontend and backend: Django REST Framework for the API and **Flet 0.84** for the user interface, talking to each other only through `/api/v1/`. A second, server-rendered view of the same database — **DataDesk**, at `/datadesk/` and off by default — exists for maintaining the catalogue by hand, faster than any screen of the public app. The separation allows future extensibility and a mobile client.

### Success Metrics

- User adoption and retention rates
- Collection completeness and accuracy
- System performance and uptime
- User satisfaction with interface and features
- Data security and privacy compliance