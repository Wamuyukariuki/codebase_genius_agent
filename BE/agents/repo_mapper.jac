walker repo_mapper_agent {
    has github_url: str;
    has file_tree: dict;
    has readme_summary: dict;
    has local_path: str;
    has status: str;        # success, error, or partial
    has error_msg: str;

    can py
    with entry {
        print("🗺️ Repo Mapper: Starting repository analysis");
        
        # Initialize status
        here.status = "processing";
        here.error_msg = "";

        # Clone repository with proper error handling
        try {
            clone_result = py.exec("""
import sys
sys.path.append('./utils')
from git_utils import GitHelper

helper = GitHelper()
github_url = """ + repr(github_url) + """
result = helper.clone_repository(github_url)
return result
""");

            if (!clone_result or !clone_result.get('success', False)) {
                here.status = "error";
                here.error_msg = "Clone failed: " + str(clone_result.get('error', 'Unknown error'));
                print(here.error_msg);
                yield here;
                return;
            }

            here.local_path = clone_result['path'];
            print("✓ Repository cloned to: " + here.local_path);
        } except Exception as e {
            here.status = "error";
            here.error_msg = "Clone exception: " + str(e);
            print(here.error_msg);
            yield here;
            return;
        }

        # Generate file tree with proper error handling
        try {
            tree_result = py.exec("""
import sys
sys.path.append('./utils')
from git_utils import GitHelper

helper = GitHelper()
local_path = """ + repr(here.local_path) + """
result = helper.build_file_tree(local_path)
return result
""");

            if (!tree_result or !tree_result.get('success', False)) {
                here.status = "error";
                here.error_msg = "File tree generation failed: " + str(tree_result.get('error', 'Unknown error'));
                print(here.error_msg);
                yield here;
                return;
            }

            here.file_tree = tree_result['tree'];
            total_files = tree_result.get('stats', {}).get('total_files', 0);
            print("✓ File tree generated with " + str(total_files) + " files");
        } except Exception as e {
            here.status = "error";
            here.error_msg = "File tree exception: " + str(e);
            print(here.error_msg);
            yield here;
            return;
        }

        # Read and summarize README
        try {
            readme_content = py.exec("""
import sys
sys.path.append('./utils')
from git_utils import GitHelper

helper = GitHelper()
local_path = """ + repr(here.local_path) + """
content = helper.read_readme(local_path)
return content if content else None
""");

            if (readme_content == None or readme_content == "") {
                here.readme_summary = {
                    "summary": "", 
                    "note": "README not found or empty",
                    "full_readme": ""
                };
                print("⚠ README file not found or empty");
            } else {
                # Proper summarization with safe string handling
                summarized = py.exec("""
def summarize_text(text, max_length=500):
    if not text or not isinstance(text, str):
        return ""
    
    # Clean the text
    text = text.strip()
    
    # Truncate if needed
    if len(text) > max_length:
        return text[:max_length] + "..."
    return text

content = """ + repr(readme_content) + """
return summarize_text(content)
""");

                here.readme_summary = {
                    "summary": summarized, 
                    "full_readme": readme_content,
                    "note": "Placeholder summarization - replace with LLM"
                };
                print("✓ README processed (" + str(len(readme_content)) + " chars)");
            }
        } except Exception as e {
            # Don't fail the whole process for README issues
            here.readme_summary = {
                "summary": "", 
                "error": str(e),
                "note": "README processing failed"
            };
            print("⚠ README processing error: " + str(e));
        }

        here.status = "success";
        print("✅ Repository mapping completed successfully");
        
        yield here;

        # Spawn next agent
        spawn code_analyzer_agent;
    }
}