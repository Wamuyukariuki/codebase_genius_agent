walker doc_genie_agent {
    has input template = "standard";
    has output documentation_path;
    
    can doc_genie.generate_markdown;
    can doc_genie.create_diagrams;
    
    with entry {
        std.out("📝 DocGenie: Starting documentation generation");
        
        if (!here.file_tree or !here.code_graph) {
            std.err("Missing required data for documentation generation");
            disengage;
        }
        
        // Generate markdown content
        var markdown_content = py.exec('''
import sys
sys.path.append('./utils')
from doc_generator import DocGenerator

file_tree = ''' + str(here.file_tree) + '''
code_graph = ''' + str(here.code_graph) + '''
readme_summary = ''' + str(here.readme_summary or "") + '''

generator = DocGenerator()
return generator.generate_markdown_documentation(
    file_tree, 
    readme_summary, 
    code_graph,
    "''' + here.name + '''"
)
''');
        
        // Create diagrams
        var diagrams = py.exec('''
import sys
sys.path.append('./utils')
from diagram_generator import DiagramGenerator

code_graph = ''' + str(here.code_graph) + '''
diagram_gen = DiagramGenerator()
return {
    'class_diagram': diagram_gen.generate_class_diagram(code_graph),
    'call_graph': diagram_gen.generate_function_call_graph(code_graph)
}
''');
        
        // Save final documentation
        here.documentation_path = py.exec('''
import os
import datetime

output_dir = './outputs/''' + here.name + ''''
os.makedirs(output_dir, exist_ok=True)

doc_path = os.path.join(output_dir, 'documentation.md')

# Combine markdown and diagrams
full_content = ''' + str(markdown_content) + '''

# Add diagrams
if ''' + str(diagrams) + '''['class_diagram']:
    full_content += "\\n\\n## Architecture Diagrams\\n\\n"
    full_content += "### Class Diagram\\n\\n"
    full_content += "```mermaid\\n"
    full_content += ''' + str(diagrams) + '''['class_diagram']
    full_content += "\\n```\\n"

if ''' + str(diagrams) + '''['call_graph']:
    full_content += "\\n### Function Call Graph\\n\\n"
    full_content += "```mermaid\\n"
    full_content += ''' + str(diagrams) + '''['call_graph']
    full_content += "\\n```\\n"

with open(doc_path, 'w') as f:
    f.write(full_content)

return doc_path
''');
        
        std.out("🎉 Codebase Genius: Documentation pipeline completed!");
        std.out("Documentation generated at: ", here.documentation_path);
        
        report {
            "status": "success",
            "documentation_path": here.documentation_path,
            "repository": here.name
        };
    }
}