walker code_analyzer_agent {
    has input analysis_depth = "high_impact";
    has output code_graph;
    
    can code_analyzer.parse_source_files;
    can code_analyzer.build_code_context_graph;
    
    with entry {
        std.out("🔍 Code Analyzer: Starting code analysis");
        
        if (!here.local_path) {
            std.err("No local repository path found");
            disengage;
        }
        
        // Parse source files and build AST
        var parsed_files = py.exec('''
import sys
sys.path.append('./utils')
from parser_utils import ParserUtils
import os

parsed_files = []
for root, dirs, files in os.walk("''' + here.local_path + '''"):
    for file in files:
        if file.endswith('.py') or file.endswith('.jac'):
            file_path = os.path.join(root, file)
            parsed_data = ParserUtils.parse_python_file(file_path)
            parsed_files.append(parsed_data)
return parsed_files
''');
        
        // Build Code Context Graph
        here.code_graph = py.exec('''
import sys
sys.path.append('./utils')
from parser_utils import ParserUtils
return ParserUtils.build_code_context_graph(''' + str(parsed_files) + ''')
''');
        
        std.out("Code analysis completed");
        std.out("Code Context Graph built with", here.code_graph['nodes'].length, "nodes");
        
        // Continue to documentation generation
        spawn here walker::doc_genie_agent();
    }
}