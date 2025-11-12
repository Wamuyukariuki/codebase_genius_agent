"""Code analyzer agent for parsing source files and building code context graph."""

walker code_analyzer_agent {
    has analysis_depth: str = "high_impact";
    has code_graph: dict = {};
    has status: str = "running";
    has error_details: str = "";
    has entities_found: int = 0;
    has warnings: list = [];
    
    can py
    with entry {
        print("🔍 Code Analyzer: Starting code analysis");
        
        # Check if previous agent succeeded
        prev_status = getattr(here, 'status', 'unknown');
        if prev_status == "error" {
            here.status = "skipped";
            here.error_details = "Skipping analysis: Previous agent failed";
            print(here.error_details);
            spawn doc_genie_agent;
        } else {
            # Use 'here' to reference the current node
            local_repo_path = getattr(here, 'local_path', None);
            
            if not local_repo_path {
                here.status = "failed";
                here.error_details = "Code Analyzer: No local repository path found";
                print(here.error_details);
                spawn doc_genie_agent;
            } else {
                # --- 1. Parse source files ---
                parsed_result = py.exec("""
import sys
sys.path.append('./utils')
from parser_utils import ParserUtils
import os
import json

local_path = """ + repr(local_repo_path) + """

parsed_files = []
entity_count = 0
errors = []
result = {}

if not os.path.exists(local_path) or not os.path.isdir(local_path):
    result = {
        'status': 'error',
        'error': 'Invalid path',
        'parsed_files': [],
        'entity_count': 0
    }
else:
    try:
        for root, dirs, files in os.walk(local_path):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('venv', 'node_modules', '__pycache__')]
            
            for file in files:
                if file.endswith('.py') or file.endswith('.jac'):
                    file_path = os.path.join(root, file)
                    try:
                        parsed_data = ParserUtils.parse_source_file(file_path)
                        if parsed_data:
                            parsed_files.append(parsed_data)
                            entity_count += len(parsed_data.get('entities', []))
                    except Exception as e:
                        errors.append({'file': file_path, 'error': str(e)})
        
        result = {
            'status': 'success',
            'parsed_files': parsed_files,
            'entity_count': entity_count,
            'errors': errors
        }
    except Exception as e:
        result = {
            'status': 'error',
            'error': str(e),
            'parsed_files': [],
            'entity_count': 0
        }

json.dumps(result)
""");
                
                # Parse JSON result
                parsed_data = py.exec("""
import json
result_str = """ + repr(parsed_result) + """
try:
    json.loads(result_str)
except:
    {'status': 'error', 'error': 'JSON parse failed'}
""");
                
                parse_status = parsed_data.get('status', 'error') if parsed_data else 'error';
                
                if parse_status == 'error' {
                    here.status = "failed";
                    here.error_details = "Parser failed: " + str(parsed_data.get('error', 'Unknown'));
                    print(here.error_details);
                    spawn doc_genie_agent;
                } else {
                    # Track warnings
                    error_list = parsed_data.get('errors', []);
                    if error_list and len(error_list) > 0 {
                        here.warnings = error_list;
                        print("⚠️  Encountered " + str(len(here.warnings)) + " parsing errors");
                    }
                    
                    # --- 2. Build Code Context Graph ---
                    graph_result = py.exec("""
import sys
sys.path.append('./utils')
from parser_utils import ParserUtils
import json

parsed_files_data = """ + repr(parsed_data.get('parsed_files', [])) + """

try:
    code_graph = ParserUtils.build_code_context_graph(parsed_files_data)
    result = {
        'status': 'success',
        'graph': code_graph,
        'entity_count': len(parsed_files_data)
    }
except Exception as e:
    result = {
        'status': 'error',
        'error': str(e)
    }

json.dumps(result)
""");
                    
                    # Parse graph result
                    graph_data = py.exec("""
import json
result_str = """ + repr(graph_result) + """
json.loads(result_str)
""");
                    
                    graph_status = graph_data.get('status', 'error') if graph_data else 'error';
                    
                    if graph_status == 'error' {
                        here.status = "failed";
                        here.error_details = "Graph building failed: " + str(graph_data.get('error', ''));
                        print(here.error_details);
                        spawn doc_genie_agent;
                    } else {
                        # Success!
                        here.code_graph = graph_data.get('graph', {});
                        here.entities_found = parsed_data.get('entity_count', 0);
                        
                        warn_count = len(here.warnings) if hasattr(here, 'warnings') else 0;
                        here.status = "success" if warn_count == 0 else "partial_success";
                        
                        print("✅ Code analysis completed. CCG built with " + str(here.entities_found) + " entities.");
                        spawn doc_genie_agent;
                    }
                }
            }
        }
    }
}