"""Documentation generation agent."""

walker doc_genie_agent {
    # Non-default attributes FIRST
    has documentation_path: str;
    has repo_name: str;
    has file_tree: dict;
    has code_graph: dict;
    has readme_summary: dict;
    
    # Default attributes LAST
    has template: str = "standard";
    has output_base_dir: str = "./outputs";
    has status: str = "processing";
    has warnings: list = [];
    
    can py
    with entry {
        print("📝 DocGenie: Starting documentation generation");
        
        # Check previous agent status
        prev_status = getattr(here, 'status', 'unknown');
        if prev_status in ["error", "failed"] {
            print("⚠️  Previous agent failed, attempting partial documentation");
            here.warnings.append("Previous agent failure detected");
        }
        
        # Safely get required attributes with defaults
        here.repo_name = getattr(here, 'repo_name', 'unknown');
        here.file_tree = getattr(here, 'file_tree', {});
        here.code_graph = getattr(here, 'code_graph', {});
        here.readme_summary = getattr(here, 'readme_summary', {});
        
        # Validate required data
        has_file_tree = bool(here.file_tree);
        has_code_graph = bool(here.code_graph);
        
        if not has_file_tree and not has_code_graph {
            print("❌ Missing all required data for documentation generation");
            here.status = "failed";
            report {
                "status": "failed",
                "error": "No file tree or code graph available",
                "repository": here.repo_name
            };
        } else {
            if not has_file_tree {
                here.warnings.append("File tree missing - documentation may be incomplete");
            }
            
            if not has_code_graph {
                here.warnings.append("Code graph missing - no code analysis available");
            }
            
            # --- 1. Generate Markdown Documentation ---
            markdown_result = py.exec("""
import sys
sys.path.append('./utils')
from doc_generator import DocGenerator
import json

try:
    generator = DocGenerator()
    result = generator.generate_markdown_documentation(
        file_tree=""" + repr(here.file_tree) + """,
        readme_summary=""" + repr(here.readme_summary) + """,
        code_graph=""" + repr(here.code_graph) + """,
        repo_name=""" + repr(here.repo_name) + """
    )
    
    if not result:
        final_result = {
            'status': 'error',
            'content': '# Documentation Generation Failed\\n\\nNo content generated.',
            'error': 'Empty result from generator'
        }
    else:
        final_result = {
            'status': 'success',
            'content': result
        }
    
except Exception as e:
    final_result = {
        'status': 'error',
        'content': f'# Documentation Generation Error\\n\\n{str(e)}',
        'error': str(e)
    }

json.dumps(final_result)
""");
            
            # Parse markdown result
            md_data = py.exec("""
import json
result = """ + repr(markdown_result) + """
json.loads(result)
""");
            
            if md_data.get('status') == 'error' {
                here.warnings.append("Markdown generation error: " + md_data.get('error', 'Unknown'));
                print("⚠️  Warning: " + md_data.get('error', 'Markdown generation failed'));
            }
            
            markdown_content = md_data.get('content', '# Documentation\\n\\nNo content generated.');
            print("✓ Markdown documentation generated (" + str(len(markdown_content)) + " chars)");
            
            # --- 2. Generate Diagrams ---
            diagram_result = py.exec("""
import sys
sys.path.append('./utils')
from diagram_generator import DiagramGenerator
import json

code_graph = """ + repr(here.code_graph) + """

try:
    diagram_gen = DiagramGenerator()
    class_diagram = diagram_gen.generate_class_diagram(code_graph)
    call_graph = diagram_gen.generate_function_call_graph(code_graph)
    
    final_result = {
        'status': 'success',
        'class_diagram': class_diagram if class_diagram else '',
        'call_graph': call_graph if call_graph else '',
        'has_diagrams': bool(class_diagram or call_graph)
    }
    
except Exception as e:
    final_result = {
        'status': 'error',
        'error': str(e),
        'class_diagram': '',
        'call_graph': '',
        'has_diagrams': False
    }

json.dumps(final_result)
""");
            
            # Parse diagram result
            diagrams = py.exec("""
import json
result = """ + repr(diagram_result) + """
json.loads(result)
""");
            
            # Check diagram status - use elif instead of else if
            if diagrams.get('status') == 'error' {
                here.warnings.append("Diagram generation failed: " + diagrams.get('error', 'Unknown'));
                print("⚠️  Warning: Diagram generation failed - " + diagrams.get('error', ''));
            } elif diagrams.get('has_diagrams') {
                print("✓ Architecture diagrams generated");
            } else {
                print("ℹ️  No diagrams generated (empty code graph)");
            }
            
            # --- 3. Save Documentation ---
            save_result = py.exec("""
import sys
sys.path.append('./utils')
from doc_generator import DocGenerator
import json

try:
    result = DocGenerator.save_documentation(
        repo_name=""" + repr(here.repo_name) + """,
        markdown_content=""" + repr(markdown_content) + """,
        diagrams=""" + repr(diagrams) + """,
        output_base_dir=""" + repr(here.output_base_dir) + """
    )
    json.dumps(result)
    
except Exception as e:
    json.dumps({
        'status': 'error',
        'error': str(e),
        'doc_path': None
    })
""");
            
            # Parse save result
            save_data = py.exec("""
import json
result = """ + repr(save_result) + """
json.loads(result)
""");
            
            if save_data.get('status') == 'error' {
                print("❌ Error: Failed to save documentation - " + save_data.get('error', 'Unknown'));
                here.status = "failed";
                report {
                    "status": "failed",
                    "error": "Failed to save documentation: " + save_data.get('error', 'Unknown'),
                    "repository": here.repo_name,
                    "warnings": here.warnings
                };
            } else {
                here.documentation_path = save_data.get('doc_path', '');
                
                # Determine final status
                if len(here.warnings) > 0 {
                    here.status = "partial_success";
                    print("⚠️  Documentation pipeline completed with warnings:");
                    for warning in here.warnings {
                        print("   - " + warning);
                    }
                } else {
                    here.status = "success";
                    print("✅ Documentation pipeline completed successfully!");
                }
                
                print("📄 Documentation saved to: " + here.documentation_path);
                
                # Report comprehensive results
                report {
                    "status": here.status,
                    "documentation_path": here.documentation_path,
                    "repository": here.repo_name,
                    "has_class_diagram": bool(diagrams.get('class_diagram', '')),
                    "has_call_graph": bool(diagrams.get('call_graph', '')),
                    "warnings": here.warnings,
                    "warning_count": len(here.warnings),
                    "timestamp": py.exec("from datetime import datetime; datetime.now().isoformat()")
                };
            }
        }
    }
}