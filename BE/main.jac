walker repo_mapper_agent {
    has github_url: str;
    has local_path: str;           
    has file_tree: dict;             
    has readme_summary: dict;
    has status: str = "initialized";
    has error_details: dict = {};

    can py   
    with entry {
        print("🗺️ Repo Mapper: Starting repository analysis for " + github_url);

        # Clone repository with safe string handling
        clone_result = py.exec("""
import sys
sys.path.append('./utils')
from git_utils import GitUtils

github_url = """ + repr(github_url) + """
try:
    result = GitUtils.clone_repository(github_url)
    if not result:
        result = {'success': False, 'error': 'No result returned'}
except Exception as e:
    result = {'success': False, 'error': str(e)}
return result
""");

        if not clone_result.get('success', False) {
            error_msg = clone_result.get('error', 'Unknown clone error');
            print("❌ Error cloning repo: " + error_msg);
            here.status = "clone_failed";
            here.error_details['clone'] = error_msg;
            disengage;
        }

        here.local_path = clone_result.get('path', '');
        if not here.local_path {
            print("❌ Clone succeeded but no path returned");
            here.status = "clone_failed";
            here.error_details['clone'] = "No local path provided";
            disengage;
        }

        here.status = "cloned";
        print("✓ Repository cloned to: " + here.local_path);

        # Generate file tree with error handling
        file_tree_result = py.exec("""
import sys
sys.path.append('./utils')
from git_utils import GitUtils

local_path = """ + repr(here.local_path) + """
try:
    result = GitUtils.build_file_tree(local_path)
    if not result:
        result = {'success': False, 'error': 'No result returned'}
except Exception as e:
    result = {'success': False, 'error': str(e)}
return result
""");

        if not file_tree_result.get('success', False) {
            error_msg = file_tree_result.get('error', 'Unknown file tree error');
            print("⚠️ Warning: Error generating file tree: " + error_msg);
            here.file_tree = {};
            here.error_details['file_tree'] = error_msg;
        } else {
            here.file_tree = file_tree_result.get('tree', {});
            stats = file_tree_result.get('stats', {});
            total_files = stats.get('total_files', 0);
            print("✓ File tree generated with " + str(total_files) + " files");
        }

        here.status = "file_tree_processed";

        # Summarize README with error handling
        readme_summary_result = py.exec("""
import sys
sys.path.append('./utils')
from git_utils import GitUtils

local_path = """ + repr(here.local_path) + """
try:
    result = GitUtils.read_readme_summary(local_path)
except Exception as e:
    result = None
return result
""");

        if readme_summary_result is None or readme_summary_result == {} {
            print("ℹ️ No README summary available");
            here.readme_summary = {
                'available': False,
                'note': 'README not found or could not be processed'
            };
        } else {
            here.readme_summary = readme_summary_result;
            print("✓ README summarized");
        }

        here.status = "readme_processed";

        # Final status
        if here.status == "readme_processed" or here.status == "file_tree_processed" {
            here.status = "success";
            print("✅ Repository mapping completed");
        } else {
            here.status = "partial_success";
            print("⚠️ Repository mapping completed with warnings");
        }

        # Spawn next agent only if we have minimum required data
        if here.local_path and here.file_tree {
            print("🚀 Spawning code analyzer agent...");
            spawn code_analyzer_agent;
        } else {
            print("⚠️ Skipping code analyzer - insufficient data");
        }
    }
}