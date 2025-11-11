import streamlit as st
import requests
import json
import time
from datetime import datetime
from typing import Optional, Dict, Any

# Configuration
BACKEND_URL = "http://localhost:8000"
POLLING_INTERVAL = 2  # seconds

# Page configuration
st.set_page_config(
    page_title="Codebase Genius",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .status-success { color: #28a745; font-weight: bold; }
    .status-error { color: #dc3545; font-weight: bold; }
    .status-processing { color: #ffc107; font-weight: bold; }
    .repo-card {
        padding: 1rem;
        border-radius: 0.5rem;
        border: 1px solid #ddd;
        margin-bottom: 1rem;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'processing' not in st.session_state:
    st.session_state.processing = False
if 'last_result' not in st.session_state:
    st.session_state.last_result = None
if 'repositories' not in st.session_state:
    st.session_state.repositories = []
if 'current_repo_id' not in st.session_state:
    st.session_state.current_repo_id = None


def make_api_call(endpoint: str, data: Dict[str, Any]) -> Optional[Dict]:
    """Make API call with error handling"""
    try:
        response = requests.post(
            f"{BACKEND_URL}{endpoint}",
            json=data,
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"API Error: {response.status_code} - {response.text}")
            return None
            
    except requests.exceptions.Timeout:
        st.error("Request timed out. The backend may be slow or unresponsive.")
        return None
    except requests.exceptions.ConnectionError:
        st.error(f"Cannot connect to backend at {BACKEND_URL}. Is the server running?")
        return None
    except Exception as e:
        st.error(f"Unexpected error: {str(e)}")
        return None


def validate_github_url(url: str) -> bool:
    """Validate GitHub URL format"""
    if not url:
        return False
    
    # Basic validation
    valid_prefixes = [
        "https://github.com/",
        "http://github.com/",
        "github.com/"
    ]
    
    return any(url.startswith(prefix) for prefix in valid_prefixes)


def start_documentation_generation(github_url: str) -> Optional[str]:
    """Start documentation generation process"""
    result = make_api_call(
        "/js/walker_run",
        {
            "name": "generate_docs",
            "ctx": {"github_url": github_url}
        }
    )
    
    if result:
        # Extract repository ID if available
        repo_id = result.get('report', [{}])[0].get('repo_id')
        return repo_id
    
    return None


def get_repository_status(repo_id: Optional[str] = None) -> list:
    """Get status of repositories"""
    result = make_api_call(
        "/js/walker_run",
        {
            "name": "list_repositories",
            "ctx": {"repo_id": repo_id} if repo_id else {}
        }
    )
    
    if result:
        return result.get('report', [])
    
    return []


def format_status_badge(status: str) -> str:
    """Format status with colored badge"""
    status_map = {
        'success': ('✅', 'status-success'),
        'processing': ('⏳', 'status-processing'),
        'cloned': ('📦', 'status-processing'),
        'analyzing': ('🔍', 'status-processing'),
        'error': ('❌', 'status-error'),
        'failed': ('❌', 'status-error')
    }
    
    icon, css_class = status_map.get(status.lower(), ('ℹ️', ''))
    return f'{icon} <span class="{css_class}">{status.upper()}</span>'


# Main UI
st.title("🦸 Codebase Genius")
st.subheader("AI-Powered Code Documentation System")

# Sidebar
with st.sidebar:
    st.header("⚙️ Configuration")
    
    github_url = st.text_input(
        "GitHub Repository URL",
        placeholder="https://github.com/username/repository",
        value="https://github.com/jaseci-labs/jaclang",
        help="Enter the full GitHub repository URL"
    )
    
    # Validate URL
    if github_url and not validate_github_url(github_url):
        st.warning("⚠️ Invalid GitHub URL format")
    
    col1, col2 = st.columns(2)
    
    with col1:
        generate_btn = st.button(
            "🚀 Generate Docs",
            type="primary",
            disabled=st.session_state.processing or not validate_github_url(github_url),
            use_container_width=True
        )
    
    with col2:
        refresh_btn = st.button(
            "🔄 Refresh",
            use_container_width=True
        )
    
    if generate_btn:
        if validate_github_url(github_url):
            st.session_state.processing = True
            
            with st.spinner("🔄 Starting documentation generation..."):
                repo_id = start_documentation_generation(github_url)
                
                if repo_id:
                    st.success("✅ Documentation generation started!")
                    st.session_state.current_repo_id = repo_id
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("❌ Failed to start documentation generation")
                    st.session_state.processing = False
    
    st.divider()
    
    # Advanced Options
    with st.expander("🔧 Advanced Options"):
        output_format = st.selectbox(
            "Output Format",
            ["Markdown", "HTML", "PDF"],
            help="Choose the documentation output format"
        )
        
        include_diagrams = st.checkbox(
            "Include Architecture Diagrams",
            value=True,
            help="Generate Mermaid diagrams for code structure"
        )
        
        analyze_depth = st.slider(
            "Analysis Depth",
            min_value=1,
            max_value=5,
            value=3,
            help="How deep to analyze the codebase"
        )
    
    st.divider()
    
    # Connection Status
    st.caption("🔌 Backend Status")
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=2)
        if response.status_code == 200:
            st.success("✅ Connected")
        else:
            st.error("⚠️ Backend Error")
    except:
        st.error("❌ Disconnected")

# Main Content Area
tab1, tab2, tab3 = st.tabs(["📊 Dashboard", "📝 Documentation", "ℹ️ Help"])

with tab1:
    st.header("Repository Status Dashboard")
    
    # Auto-refresh when processing
    if st.session_state.processing or refresh_btn:
        repos = get_repository_status(st.session_state.current_repo_id)
        st.session_state.repositories = repos
        
        # Check if processing is complete
        if st.session_state.current_repo_id and repos:
            current_repo = repos[0]
            if current_repo.get('status') in ['success', 'error', 'failed']:
                st.session_state.processing = False
    
    # Display repositories
    if st.session_state.repositories:
        for idx, repo in enumerate(st.session_state.repositories):
            with st.container():
                col1, col2, col3 = st.columns([3, 2, 1])
                
                with col1:
                    repo_name = repo.get('name', 'Unknown Repository')
                    st.markdown(f"### {repo_name}")
                    st.caption(f"URL: {repo.get('url', 'N/A')}")
                
                with col2:
                    status = repo.get('status', 'unknown')
                    st.markdown(
                        format_status_badge(status),
                        unsafe_allow_html=True
                    )
                    
                    timestamp = repo.get('timestamp', 'N/A')
                    if timestamp != 'N/A':
                        st.caption(f"Updated: {timestamp}")
                
                with col3:
                    if st.button("📄 View Docs", key=f"view_{idx}"):
                        st.session_state.last_result = repo
                
                # Progress information
                if status == 'processing':
                    progress = repo.get('progress', {})
                    current_step = progress.get('current_step', 'Initializing')
                    st.progress(
                        progress.get('percentage', 0) / 100,
                        text=current_step
                    )
                
                # Error details
                if status in ['error', 'failed']:
                    with st.expander("🔍 Error Details"):
                        st.error(repo.get('error_message', 'Unknown error'))
                
                st.divider()
    else:
        st.info("ℹ️ No repositories processed yet. Start by generating documentation for a repository.")

with tab2:
    st.header("Generated Documentation")
    
    if st.session_state.last_result:
        result = st.session_state.last_result
        
        # Documentation viewer
        doc_path = result.get('documentation_path')
        if doc_path:
            st.success(f"📄 Documentation available at: `{doc_path}`")
            
            # Try to load and display the documentation
            try:
                with open(doc_path, 'r') as f:
                    doc_content = f.read()
                    st.markdown(doc_content)
            except Exception as e:
                st.warning(f"Could not load documentation file: {str(e)}")
        else:
            st.info("Documentation is being generated. Check back soon!")
        
        # Display raw result
        with st.expander("🔍 Raw Result Data"):
            st.json(result)
    else:
        # Example documentation
        st.markdown("""
        ## 📖 Example Documentation Output
        
        Once documentation is generated, it will appear here with:
        
        ### 📋 Project Overview
        - Project description from README
        - Key features and technologies
        - Setup instructions
        
        ### 📁 File Structure
        ```
        src/
          ├── main.py
          ├── utils/
          │   ├── helpers.py
          │   └── validators.py
          └── models/
              └── data.py
        ```
        
        ### 🔌 API Reference
        Detailed documentation of classes, functions, and methods
        
        ### 🏗️ Architecture Diagrams
        Visual representations of code structure and dependencies
        """)

with tab3:
    st.header("📚 How to Use")
    
    st.markdown("""
    ### Getting Started
    
    1. **Enter GitHub URL**: Paste the full GitHub repository URL in the sidebar
    2. **Configure Options**: (Optional) Adjust advanced settings
    3. **Generate Documentation**: Click the "🚀 Generate Docs" button
    4. **Monitor Progress**: Watch the status dashboard for real-time updates
    5. **View Results**: Access the generated documentation in the Documentation tab
    
    ---
    
    ### System Features
    
    - 🔍 **Automatic Code Analysis**: Intelligently scans repository structure
    - 📝 **Comprehensive Documentation**: Generates detailed API references
    - 🏗️ **Architecture Diagrams**: Creates visual representations using Mermaid
    - 🔄 **Real-time Updates**: Live status tracking during generation
    - 📊 **Multi-Repository Support**: Manage multiple documentation projects
    
    ---
    
    ### Troubleshooting
    
    **Backend Connection Issues:**
    - Ensure the backend server is running on `localhost:8000`
    - Check the connection status indicator in the sidebar
    
    **Documentation Generation Fails:**
    - Verify the GitHub URL is correct and accessible
    - Check if the repository is public (private repos may require authentication)
    - Review error details in the status dashboard
    
    **Slow Processing:**
    - Large repositories may take several minutes to process
    - The system will show progress updates in real-time
    
    ---
    
    ### API Endpoints
    
    The system uses the following backend endpoints:
    - `POST /js/walker_run` - Main walker execution endpoint
    - `GET /health` - Backend health check
    
    For more information, see the backend API documentation.
    """)

# Footer
st.divider()
st.caption(f"Codebase Genius v1.0 | Backend: {BACKEND_URL} | Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")