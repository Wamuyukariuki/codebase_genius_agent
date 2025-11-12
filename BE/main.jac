"""
Codebase Genius - AI-Powered Code Documentation System
Main entry point and walker orchestration
"""

# Import agents
import agents.repo_mapper;
import agents.code_analyzer;
import agents.doc_genie;


# Root node definition
node root {
    has name: str = "codebase_genius_root";
}

# Repository node to store state
node repository {
    has github_url: str;
    has repo_name: str = "";
    has local_path: str = "";
    has file_tree: dict = {};
    has code_graph: dict = {};
    has readme_summary: dict = {};
    has status: str = "pending";
    has error_msg: str = "";
    has documentation_path: str = "";
}

# Global root instance
glob root_node = root;

# Main orchestrator walker
walker generate_docs {
    has github_url: str;
    has api_key: str = "";
    has status: str = "started";
    has results: dict = {};
    
    can py
    with entry {
        print("🦸 Codebase Genius: Starting documentation generation");
        print("📍 Repository: " + self.github_url);
        
        # Validate GitHub URL
        if not self.github_url or self.github_url == "" {
            print("❌ Invalid GitHub URL provided");
            
            report {
                "status": "error",
                "stage": "validation",
                "error": "GitHub URL is required",
                "github_url": self.github_url
            };
        } else {
            # Create a repository node to hold state
            repo_node = repository(github_url=self.github_url);
            here ++> repo_node;
            
            print("\n" + "="*60);
            print("STEP 1: Repository Mapping");
            print("="*60);
            
            # Visit the repo node with the mapper agent
            visit repo_node spawn repo_mapper_agent(github_url=self.github_url);
            
            if repo_node.status == "success" or repo_node.status == "partial_success" {
                print("✅ Repository mapping completed");
                
                self.results['repo_mapping'] = {
                    "status": repo_node.status,
                    "repo_name": getattr(repo_node, 'repo_name', 'unknown'),
                    "local_path": getattr(repo_node, 'local_path', '')
                };
                
                print("\n" + "="*60);
                print("🎉 PIPELINE COMPLETED!");
                print("="*60);
                
                report {
                    "status": "success",
                    "github_url": self.github_url,
                    "repo_name": getattr(repo_node, 'repo_name', 'unknown'),
                    "documentation_path": getattr(repo_node, 'documentation_path', ''),
                    "results": self.results
                };
            } else {
                print("❌ Repository mapping failed");
                
                report {
                    "status": "failed",
                    "stage": "repo_mapping",
                    "error": getattr(repo_node, 'error_msg', 'Unknown error'),
                    "github_url": self.github_url
                };
            }
        }
    }
}

# Repository listing walker
walker list_repositories {
    has repositories: list = [];
    
    can py
    with entry {
        print("📋 Listing repositories...");
        
        repo_list = py.exec("""
import os
from datetime import datetime

output_dir = './outputs'
repositories = []

if os.path.exists(output_dir):
    for repo_name in os.listdir(output_dir):
        repo_path = os.path.join(output_dir, repo_name)
        
        if os.path.isdir(repo_path):
            doc_path = os.path.join(repo_path, 'documentation.md')
            summary_path = os.path.join(repo_path, 'summary.txt')
            
            repo_info = {
                'name': repo_name,
                'path': repo_path,
                'status': 'completed' if os.path.exists(doc_path) else 'incomplete',
                'documentation_path': doc_path if os.path.exists(doc_path) else None,
                'url': f'./outputs/{repo_name}/documentation.md'
            }
            
            if os.path.exists(summary_path):
                try:
                    stat = os.stat(summary_path)
                    repo_info['timestamp'] = datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
                except:
                    repo_info['timestamp'] = 'unknown'
            else:
                repo_info['timestamp'] = 'unknown'
            
            repositories.append(repo_info)

repositories.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
repositories
""");
        
        self.repositories = repo_list if repo_list else [];
        
        print("✓ Found " + str(len(self.repositories)) + " repositories");
        
        report self.repositories;
    }
}

# Health check walker
walker health_check {
    can py
    with entry {
        print("💚 Running health check...");
        
        health_status = py.exec("""
import os
import sys

status = {
    'status': 'healthy',
    'python_version': sys.version.split()[0],
    'cwd': os.getcwd(),
    'outputs_dir_exists': os.path.exists('./outputs'),
    'utils_dir_exists': os.path.exists('./utils'),
    'agents_dir_exists': os.path.exists('./agents')
}

status
""");
        
        print("✓ System health check completed");
        
        report health_status;
    }
}

# Entry point when module loads - Simple, no py.exec()
with entry {
    print("="*60);
    print("🦸 CODEBASE GENIUS");
    print("AI-Powered Code Documentation System");
    print("="*60);
    print("✅ System ready - Walkers available:");
    print("   - generate_docs");
    print("   - list_repositories");
    print("   - health_check");
}