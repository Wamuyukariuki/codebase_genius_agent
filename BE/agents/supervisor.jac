# -----------------------------------------------------------------
# BE/agents/supervisor.jac
# -----------------------------------------------------------------

# --- FIX ---
# 1. Include 'models' from the project root (BE/).
include models;

# Python Imports
import os;
import shutil;
# 2. Python import path is also from the root (BE/).
import from utils.git_utils { clone_repo }

# -----------------------------------------------------------------
# 👷 Walker: supervisor
# -----------------------------------------------------------------

walker supervisor {
    has repo_node: repository = null;
    has root_node: root = null;

    with entry {
        # --- FIX ---
        # 3. This is the correct check for 'null' objects.
        if not repo_node or not root_node {
            # This walker was run on server load. Do nothing.
            print("Supervisor: Loaded (not spawned).");
        
        } else {
            # This is the runtime path
            print(f"Supervisor: Starting job for {repo_node.name}");
            
            local_repo_path = "";
            try {
                base_path = root_node.data_path;
                
                clone_dir = os.path.join(base_path, "temp_clones");
                local_repo_path = os.path.join(clone_dir, repo_node.name);
                
                # --- Step 1: Cloning ---
                repo_node.status = "cloning";
                repo_node.local_path = local_repo_path;
                
                print(f"Supervisor: Cloning {repo_node.url} to {local_repo_path}");
                
                clone_result = clone_repo(
                    repo_url=repo_node.url,
                    local_path=local_repo_path
                );
                
                if not clone_result["success"] {
                    raise f"Cloning failed: {clone_result['error']}";
                }

                # --- Step 2: Hand-off ---
                print(f"Supervisor: Cloning successful. Spawning RepoMapper.");
                repo_node.status = "mapping";
                
                spawn repo_mapper(
                    repo_node = repo_node,
                    root_node = root_node 
                );
            }
            except Exception as error {
                # --- Error Handling ---
                print(f"Supervisor ERROR: Failed at cloning step. Error: {error}");
                repo_node.status = "failed";
                repo_node.error_message = str(error);
            }
        }
    }
}