import streamlit as st
import requests
import json
import time
from datetime import datetime
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv
import os

load_dotenv()

# Configuration
BACKEND_URL = "http://localhost:8000"
POLLING_INTERVAL = 2  # seconds
REQUEST_TIMEOUT = 60  # seconds for long-running operations

# Load API key from environment
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")

# Warn if API key is missing
if not API_KEY:
    st.warning("⚠️ GEMINI_API_KEY not found in environment variables. Authentication may fail.")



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
    .status-success { 
        color: #28a745; 
        font-weight: bold; 
        padding: 4px 8px;
        border-radius: 4px;
        background-color: #d4edda;
    }
    .status-error { 
        color: #dc3545; 
        font-weight: bold;
        padding: 4px 8px;
        border-radius: 4px;
        background-color: #f8d7da;
    }
    .status-processing { 
        color: #ffc107; 
        font-weight: bold;
        padding: 4px 8px;
        border-radius: 4px;
        background-color: #fff3cd;
    }
    .repo-card {
        padding: 1.5rem;
        border-radius: 0.5rem;
        border: 1px solid #e0e0e0;
        margin-bottom: 1rem;
        background-color: #f8f9fa;
    }
    .metric-card {
        text-align: center;
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #ffffff;
        border: 1px solid #e0e0e0;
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
if 'generation_start_time' not in st.session_state:
    st.session_state.generation_start_time = None
if 'api_token' not in st.session_state:
    st.session_state.api_token = API_KEY

# --- Function to attach headers ---
def get_headers() -> Dict[str, str]:
    """Get request headers (no auth needed for local backend)"""
    return {"Content-Type": "application/json"}


def make_api_call(endpoint: str, data: Dict[str, Any], timeout: int = REQUEST_TIMEOUT, include_api_key: bool = True) -> Optional[Dict]:
    """Make API call with error handling"""
    try:
        # Add API key to request data if available (backend can use this or its own .env)
        request_data = data.copy()
        if include_api_key and st.session_state.get("api_token"):
            request_data["api_key"] = st.session_state.api_token
        
        # Enhanced debug info
        st.write(f"🔍 Calling: {BACKEND_URL}{endpoint}")
        st.write(f"🔑 API Key included: {'Yes' if 'api_key' in request_data else 'No'}")
        
        # Show what's being sent (without exposing full API key)
        debug_data = request_data.copy()
        if 'api_key' in debug_data and debug_data['api_key']:
            debug_data['api_key'] = debug_data['api_key'][:10] + "..." + debug_data['api_key'][-4:]
        st.write(f"📦 Request data: {debug_data}")
        
        response = requests.post(
            f"{BACKEND_URL}{endpoint}",
            json=request_data,
            headers=get_headers(),
            timeout=timeout
        )
        
        # Debug response
        st.write(f"📡 Response Status: {response.status_code}")
        st.write(f"📄 Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 401:
            st.error("🔒 Authentication failed: Invalid or missing API key")
            st.info("💡 Your backend should now have GEMINI_API_KEY in its .env file")
            with st.expander("Backend Response"):
                st.code(response.text)
            return None
        elif response.status_code == 403:
            st.error("🔒 Access forbidden: Check your API key configuration")
            with st.expander("Backend Response"):
                st.code(response.text)
            return None
        else:
            st.error(f"❌ API Error: {response.status_code}")
            with st.expander("Error Details"):
                st.code(response.text)
            return None
            
    except requests.exceptions.Timeout:
        st.error(f"⏱️ Request timed out after {timeout} seconds")
        return None
    except requests.exceptions.ConnectionError:
        st.error(f"❌ Cannot connect to backend at {BACKEND_URL}")
        st.info("💡 Start the backend: `cd BE && jac serve main.jac --host 0.0.0.0 --port 8000`")
        return None
    except Exception as e:
        st.error(f"❌ Unexpected error: {str(e)}")
        import traceback
        st.code(traceback.format_exc())
        return None


# Sidebar API Configuration (optional - for manual override)
with st.sidebar:
    st.divider()
    
    with st.expander("🔑 API Configuration (Advanced)"):
        if API_KEY:
            masked_key = API_KEY[:10] + "..." + API_KEY[-4:]
            st.success(f"✅ Loaded from .env: {masked_key}")
        else:
            st.warning("⚠️ No API key found in .env file")
        
        st.info("""
        **How it works:**
        1. Frontend loads GEMINI_API_KEY from .env
        2. Sends it to backend with each request
        3. Backend uses it to call Gemini API
        
        **Alternative Setup:**
        Set GEMINI_API_KEY in backend's .env file instead
        """)
        
        # Toggle to test without sending API key
        send_api_key = st.checkbox(
            "Send API key to backend",
            value=True,
            help="Uncheck to let backend use its own .env file"
        )
        st.session_state.send_api_key = send_api_key
        
        # Manual override option
        manual_key = st.text_input(
            "Override API Key (optional)",
            type="password",
            placeholder="AIza...",
            help="Leave empty to use .env value"
        )
        
        if st.button("Apply Override") and manual_key:
            st.session_state.api_token = manual_key
            st.success("✅ Using manual API key")
            st.rerun()

            
def validate_github_url(url: str) -> bool:
    """Validate GitHub URL format"""
    if not url:
        return False
    
    # Basic validation
    valid_prefixes = [
        "https://github.com/",
        "http://github.com/",
        "github.com/",
        "git@github.com:"
    ]
    
    # Check if URL contains valid GitHub patterns
    is_valid = any(url.startswith(prefix) for prefix in valid_prefixes)
    
    # Additional check: must have owner/repo format
    if is_valid and "/" in url:
        parts = url.split("/")
        # Should have at least owner and repo
        return len(parts) >= 2
    
    return is_valid


def extract_repo_name(github_url: str) -> str:
    """Extract repository name from GitHub URL"""
    # Remove .git suffix if present
    url = github_url.rstrip('/').replace('.git', '')
    
    # Extract owner/repo
    if 'github.com/' in url:
        parts = url.split('github.com/')[-1].split('/')
        if len(parts) >= 2:
            return f"{parts[0]}/{parts[1]}"
    
    return "unknown"


def start_documentation_generation(github_url: str) -> Optional[Dict]:
    """Start documentation generation process"""
    st.session_state.generation_start_time = datetime.now()
    
    # Try public endpoint first, fallback to authenticated
    result = make_api_call(
        "/walker/generate_docs",
        {
            "github_url": github_url
        }
    )
    
    return result


def get_repository_list() -> List[Dict]:
    """Get list of all processed repositories"""
    result = make_api_call(
        "/walker/list_repositories",
        {},
        timeout=10
    )
    
    if result:
        # Handle both direct list and report wrapped list
        if isinstance(result, list):
            return result
        
        report = result.get('report', [])
        if isinstance(report, list):
            return report
        
        # Single report item
        if report:
            return [report]
    
    return []


@st.cache_data(ttl=60)  # Cache the health check for 60 seconds
def check_backend_health() -> Dict[str, Any]:
    """Check backend health status"""
    try:
        result = make_api_call(
            "/walker/health_check",
            {},
            timeout=5
        )
        
        if result:
            report = result.get('report', {})
            if isinstance(report, list) and len(report) > 0:
                return report[0]
            elif isinstance(report, dict):
                return report
        
        return {"status": "unknown"}
    except:
        return {"status": "error"}


def format_status_badge(status: str) -> str:
    """Format status with colored badge"""
    status_map = {
        'success': ('✅', 'status-success'),
        'completed': ('✅', 'status-success'),
        'partial_success': ('⚠️', 'status-processing'),
        'processing': ('⏳', 'status-processing'),
        'started': ('🚀', 'status-processing'),
        'error': ('❌', 'status-error'),
        'failed': ('❌', 'status-error'),
        'incomplete': ('⚠️', 'status-processing')
    }
    
    icon, css_class = status_map.get(status.lower(), ('ℹ️', ''))
    return f'{icon} <span class="{css_class}">{status.title()}</span>'


def format_duration(start_time: datetime) -> str:
    """Format duration from start time to now"""
    if not start_time:
        return "N/A"
    
    duration = datetime.now() - start_time
    seconds = int(duration.total_seconds())
    
    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:
        minutes = seconds // 60
        return f"{minutes}m {seconds % 60}s"
    else:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours}h {minutes}m"


# ===== SIDEBAR =====
with st.sidebar:
    st.header("📥 Generate Documentation")
    
    github_url = st.text_input(
        "GitHub Repository URL",
        placeholder="https://github.com/username/repository",
        value="https://github.com/jaseci-labs/jaclang",
        help="Enter the full GitHub repository URL"
    )
    
    # Validate URL
    url_valid = validate_github_url(github_url)
    if github_url and not url_valid:
        st.warning("⚠️ Invalid GitHub URL format")
    
    col1, col2 = st.columns(2)
    
    with col1:
        generate_btn = st.button(
            "🚀 Generate",
            type="primary",
            disabled=st.session_state.processing or not url_valid,
            use_container_width=True
        )
    
    with col2:
        refresh_btn = st.button(
            "🔄 Refresh",
            use_container_width=True
        )
    
    # Handle generate button
    if generate_btn and url_valid:
        st.session_state.processing = True
        st.session_state.current_repo_id = extract_repo_name(github_url)
        
        with st.spinner("🔄 Starting documentation generation..."):
            result = start_documentation_generation(github_url)
            
            if result:
                st.success("✅ Generation started!")
                st.session_state.last_result = result
                time.sleep(1)
                st.rerun()
            else:
                st.error("❌ Failed to start generation")
                st.session_state.processing = False
    
    st.divider()
    
    # Advanced Options
    with st.expander("🔧 Advanced Options"):
        st.info("Coming soon: Additional configuration options")
        
        include_diagrams = st.checkbox(
            "Include Architecture Diagrams",
            value=True,
            help="Generate Mermaid diagrams for code structure",
            disabled=True
        )
        
        analyze_depth = st.slider(
            "Analysis Depth",
            min_value=1,
            max_value=5,
            value=3,
            help="How deep to analyze the codebase",
            disabled=True
        )
    
    st.divider()
    
    # Backend Status
    st.caption("🔌 Backend Status")
    
    # Try health check
    health_status = check_backend_health()
    
    if health_status.get('status') == 'healthy':
        st.success("✅ Connected")
        
        # Show backend info
        with st.expander("ℹ️ Backend Info"):
            st.text(f"Python: {health_status.get('python_version', 'N/A')}")
            st.text(f"Working Dir: {health_status.get('cwd', 'N/A')}")
            
            # Check directories
            if health_status.get('outputs_dir_exists'):
                st.text("✓ Outputs directory")
            if health_status.get('utils_dir_exists'):
                st.text("✓ Utils directory")
            if health_status.get('agents_dir_exists'):
                st.text("✓ Agents directory")
    else:
        st.error("❌ Disconnected")
        st.caption(f"Trying: {BACKEND_URL}")


# ===== MAIN HEADER =====
st.title("🦸 Codebase Genius")
st.subheader("AI-Powered Code Documentation System")

# Processing indicator
if st.session_state.processing:
    duration = format_duration(st.session_state.generation_start_time)
    st.info(f"⏳ Processing... {duration}")

# ===== TABS =====
tab1, tab2, tab3, tab4 = st.tabs(["📊 Dashboard", "📝 Documentation", "📋 History", "ℹ️ Help"])

# ===== TAB 1: DASHBOARD =====
with tab1:
    st.header("Repository Status Dashboard")
    
    # Auto-refresh when processing
    if st.session_state.processing or refresh_btn:
        repos = get_repository_list()
        st.session_state.repositories = repos
        
        # Check if processing is complete
        if st.session_state.current_repo_id and repos:
            for repo in repos:
                if st.session_state.current_repo_id in repo.get('name', ''):
                    status = repo.get('status', 'unknown')
                    if status in ['success', 'completed', 'error', 'failed']:
                        st.session_state.processing = False
                        st.session_state.last_result = repo
                    break
    
    # Show current processing status
    if st.session_state.processing and st.session_state.current_repo_id:
        st.subheader(f"🚀 Processing: {st.session_state.current_repo_id}")
        
        # Progress indicator
        progress_col1, progress_col2, progress_col3 = st.columns(3)
        
        with progress_col1:
            st.markdown('<div class="metric-card">📦<br>Cloning</div>', unsafe_allow_html=True)
        
        with progress_col2:
            st.markdown('<div class="metric-card">🔍<br>Analyzing</div>', unsafe_allow_html=True)
        
        with progress_col3:
            st.markdown('<div class="metric-card">📝<br>Generating</div>', unsafe_allow_html=True)
        
        # Auto-refresh every few seconds
        if st.session_state.processing:
            time.sleep(POLLING_INTERVAL)
            st.rerun()
    
    st.divider()
    
    # Display last result if available
    if st.session_state.last_result:
        result = st.session_state.last_result
        
        st.subheader("📋 Latest Generation Result")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Status", result.get('status', 'Unknown').title())
        
        with col2:
            repo_name = result.get('repo_name', 'Unknown')
            st.metric("Repository", repo_name)
        
        with col3:
            doc_path = result.get('documentation_path', 'N/A')
            has_docs = "Yes" if doc_path and doc_path != 'N/A' else "No"
            st.metric("Documentation", has_docs)
        
        # Show detailed results
        with st.expander("🔍 Detailed Results"):
            st.json(result)
        
        # Link to documentation tab
        if doc_path and doc_path != 'N/A':
            st.info("📄 View the generated documentation in the **Documentation** tab")
    
    # Quick stats
    if st.session_state.repositories:
        st.divider()
        st.subheader("📊 Quick Stats")
        
        total = len(st.session_state.repositories)
        completed = sum(1 for r in st.session_state.repositories if r.get('status') == 'completed')
        failed = sum(1 for r in st.session_state.repositories if r.get('status') in ['error', 'failed'])
        
        metric_col1, metric_col2, metric_col3 = st.columns(3)
        
        with metric_col1:
            st.metric("Total Repositories", total)
        
        with metric_col2:
            st.metric("Completed", completed)
        
        with metric_col3:
            st.metric("Failed", failed)

# ===== TAB 2: DOCUMENTATION =====
with tab2:
    st.header("Generated Documentation")
    
    if st.session_state.last_result:
        result = st.session_state.last_result
        
        doc_path = result.get('documentation_path')
        
        if doc_path and doc_path != 'N/A':
            st.success(f"📄 Documentation: `{doc_path}`")
            
            # Try to load and display
            try:
                with open(doc_path, 'r', encoding='utf-8') as f:
                    doc_content = f.read()
                
                # Display with markdown
                st.markdown("---")
                st.markdown(doc_content, unsafe_allow_html=True)
                
                # Download button
                st.download_button(
                    label="⬇️ Download Documentation",
                    data=doc_content,
                    file_name=f"{result.get('repo_name', 'documentation')}.md",
                    mime="text/markdown"
                )
                
            except FileNotFoundError:
                st.warning(f"📁 File not found: {doc_path}")
                st.info("The documentation may still be generating or the path is incorrect.")
                
                # Show alternative: display result data
                st.subheader("Available Information")
                st.json(result)
                
            except Exception as e:
                st.error(f"❌ Error loading file: {str(e)}")
        else:
            st.info("⏳ Documentation is being generated. Please wait...")
            
            # Show progress if available
            if result.get('status') == 'processing':
                st.write("The system is currently processing your repository.")
                st.write("This may take several minutes depending on repository size.")
    else:
        st.info("ℹ️ No documentation generated yet. Use the sidebar to start generating documentation.")
        
        # Example documentation preview
        with st.expander("📖 Example Documentation"):
            st.markdown("""
            # Example Project Documentation
            
            ## Overview
            This is an example of generated documentation.
            
            ## File Structure
            ```
            src/
              ├── main.py
              ├── utils/
              └── models/
            ```
            
            ## API Reference
            Detailed class and function documentation would appear here.
            
            ## Architecture Diagrams
            Mermaid diagrams showing code structure would be embedded here.
            """)

# ===== TAB 3: HISTORY =====
with tab3:
    st.header("📋 Repository History")
    
    # Refresh repositories
    if st.button("🔄 Refresh History", key="refresh_history"):
        repos = get_repository_list()
        st.session_state.repositories = repos
        st.rerun()
    
    if st.session_state.repositories:
        st.write(f"Found {len(st.session_state.repositories)} processed repositories")
        
        # Display each repository
        for idx, repo in enumerate(st.session_state.repositories):
            with st.container():
                st.markdown('<div class="repo-card">', unsafe_allow_html=True)
                
                col1, col2, col3 = st.columns([3, 2, 1])
                
                with col1:
                    repo_name = repo.get('name', 'Unknown')
                    st.markdown(f"### {repo_name}")
                    
                    repo_path = repo.get('path', 'N/A')
                    if repo_path != 'N/A':
                        st.caption(f"📁 {repo_path}")
                
                with col2:
                    status = repo.get('status', 'unknown')
                    st.markdown(format_status_badge(status), unsafe_allow_html=True)
                    
                    timestamp = repo.get('timestamp', 'N/A')
                    if timestamp != 'N/A' and timestamp != 'unknown':
                        st.caption(f"🕒 {timestamp}")
                
                with col3:
                    if st.button("👁️ View", key=f"view_history_{idx}"):
                        st.session_state.last_result = repo
                        st.rerun()
                
                st.markdown('</div>', unsafe_allow_html=True)
                st.write("")  # Spacing
    else:
        st.info("📂 No repositories in history yet")

# ===== TAB 4: HELP =====
with tab4:
    st.header("📚 How to Use Codebase Genius")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🚀 Quick Start")
        st.markdown("""
        1. **Enter GitHub URL** Paste your repository URL in the sidebar
        
        2. **Click Generate** Start the documentation generation process
        
        3. **Monitor Progress** Watch real-time updates in the Dashboard
        
        4. **View Documentation** Access generated docs in the Documentation tab
        """)
        
        st.subheader("✨ Features")
        st.markdown("""
        - 🔍 **Smart Analysis**: Automatically analyzes code structure
        - 📝 **Complete Docs**: Generates comprehensive API documentation
        - 🏗️ **Diagrams**: Creates visual architecture diagrams
        - 📊 **Real-time**: Live status updates during generation
        - 📂 **History**: Track all processed repositories
        """)
    
    with col2:
        st.subheader("🔧 Troubleshooting")
        st.markdown("""
        **Backend Not Connected?**
        ```bash
        cd BE
        jac serve main.jac --host 0.0.0.0 --port 8000
        ```
        
        **Generation Failed?**
        - Verify GitHub URL is correct
        - Check repository is public
        - Review error details in Dashboard
        - Check backend console logs
        
        **Slow Processing?**
        - Large repos take several minutes
        - System shows real-time progress
        - Refresh to check latest status
        """)
        
        st.subheader("📞 Support")
        st.markdown("""
        - Check backend logs for errors
        - Verify all dependencies installed
        - Ensure Git is accessible
        - Confirm write permissions for output directory
        """)
    
    st.divider()
    
    st.subheader("🏗️ System Architecture")
    st.markdown("""
    ```
    Frontend (Streamlit)
          ↓ HTTP/REST
    Backend (Jac Server)
          ↓ Walkers
    ┌─────────────────────┐
    │  repo_mapper_agent  │ → Clone & Map Repository
    └─────────────────────┘
              ↓
    ┌─────────────────────┐
    │ code_analyzer_agent │ → Parse & Analyze Code
    └─────────────────────┘
              ↓
    ┌─────────────────────┐
    │  doc_genie_agent    │ → Generate Documentation
    └─────────────────────┘
    ```
    """)

# ===== FOOTER =====
st.divider()
st.caption(f"Codebase Genius v1.0 | Backend: {BACKEND_URL} | Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")