### A searcher for Nepali Brihat Sabdakosh, a dictionary of the Nepali Language ###

A web-based search interface for the Nepali Brihat Sabdakosh dictionary. This application allows users to search through Nepali words, definitions, grammar information, and etymology data with advanced filtering and pagination capabilities.

## Features

- **Text Search**: Search within words or definitions with flexible scope options
- **Etymology Search**: Filter by etymological origins
- **Advanced Filtering**: Filter by grammar tags, etymology presence, and number of senses
- **Exclusion Search**: Exclude specific terms from results
- **Pagination**: Navigate through large result sets efficiently

## Prerequisites

- Python 3.6 or higher
- A web browser
- Required `sabdakosh.json` file not included as it is copyrighted material. Please source it yourself.

## Installation

1. Clone or download this repository
2. Ensure `sabdakosh.json` is in the same directory as `app.py`
3. No additional dependencies required (uses Python standard library only)

## Usage

### Starting the Application

Run the application with Python:

```bash
python app.py
```

The server will start on `http://localhost:8000` by default.

### Command Line Options

- `--host HOST`: Server host (default: localhost)
- `--port PORT`: Server port (default: 8000)
- `--data-path PATH`: Path to the dictionary data file (default: sabdakosh.json)

### Using the Web Interface

1. Open your browser and navigate to `http://localhost:8000`
2. Use the search forms to find words:
   - **Text Search**: Enter search terms and choose scope (word, definition, or both)
   - **Etymology Search**: Select from available etymology origins
3. Apply filters as needed:
   - Exclude specific terms
   - Filter by grammar categories
   - Filter by etymology presence
   - Set minimum number of senses
4. Choose sorting and pagination options
5. Click search to view results

## Data Format

The application expects a JSON file (`sabdakosh.json`) as compiled by Nepal Pragya Pratisthan 

## API Endpoints

- `GET /`: Serves the main search interface
- `GET /search`: Returns search results in JSON format
- `GET /stats`: Returns dictionary statistics