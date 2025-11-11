"""
Code parsing utilities using Tree-sitter for Python and Jac code analysis.
Builds a Code Context Graph (CCG) capturing relationships between code elements.
"""

import os
from pathlib import Path
from typing import Dict, List, Optional, Set
from dataclasses import dataclass, field
import logging
import tree_sitter_python as tspython
from tree_sitter import Language, Parser, Node

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------
# Dataclasses for structured code metadata
# ---------------------------------------------------------------------

@dataclass
class FunctionInfo:
    """Information about a function."""
    name: str
    file_path: str
    start_line: int
    end_line: int
    parameters: List[str] = field(default_factory=list)
    return_type: Optional[str] = None
    docstring: Optional[str] = None
    calls: Set[str] = field(default_factory=set)
    called_by: Set[str] = field(default_factory=set)
    decorators: List[str] = field(default_factory=list)
    is_async: bool = False
    is_method: bool = False
    class_name: Optional[str] = None


@dataclass
class ClassInfo:
    """Information about a class."""
    name: str
    file_path: str
    start_line: int
    end_line: int
    docstring: Optional[str] = None
    base_classes: List[str] = field(default_factory=list)
    methods: List[str] = field(default_factory=list)
    attributes: List[str] = field(default_factory=list)
    decorators: List[str] = field(default_factory=list)


@dataclass
class ImportInfo:
    """Information about an import."""
    module: str
    names: List[str] = field(default_factory=list)
    alias: Optional[str] = None
    is_from_import: bool = False
    file_path: str = ""


@dataclass
class CodeContextGraph:
    """Code Context Graph (CCG) representing relationships in the codebase."""
    functions: Dict[str, FunctionInfo] = field(default_factory=dict)
    classes: Dict[str, ClassInfo] = field(default_factory=dict)
    imports: List[ImportInfo] = field(default_factory=list)
    files_analyzed: Set[str] = field(default_factory=set)
    
    def add_function(self, func: FunctionInfo):
        key = f"{func.file_path}::{func.name}"
        if func.class_name:
            key = f"{func.file_path}::{func.class_name}.{func.name}"
        self.functions[key] = func
    
    def add_class(self, cls: ClassInfo):
        key = f"{cls.file_path}::{cls.name}"
        self.classes[key] = cls
    
    def get_function_calls(self, function_name: str) -> List[FunctionInfo]:
        results = []
        for func in self.functions.values():
            if function_name in func.calls or function_name in func.called_by:
                results.append(func)
        return results
    
    def get_class_hierarchy(self, class_name: str) -> Dict[str, List[str]]:
        hierarchy = {"parents": [], "children": []}
        for cls in self.classes.values():
            if cls.name == class_name:
                hierarchy["parents"] = cls.base_classes
            if class_name in cls.base_classes:
                hierarchy["children"].append(cls.name)
        return hierarchy
    
    def get_stats(self) -> Dict[str, int]:
        return {
            "total_functions": len(self.functions),
            "total_classes": len(self.classes),
            "total_imports": len(self.imports),
            "files_analyzed": len(self.files_analyzed),
            "async_functions": sum(1 for f in self.functions.values() if f.is_async),
            "methods": sum(1 for f in self.functions.values() if f.is_method)
        }


# ---------------------------------------------------------------------
# Parser Implementation
# ---------------------------------------------------------------------

class CodeParser:
    """Parser for Python and Jac code using Tree-sitter."""
    
    def __init__(self):
        """Initialize the parser with Python language."""
        self.python_language = Language(tspython.language())
        self.parser = Parser(self.python_language)
        self.ccg = CodeContextGraph()
    
    # ---------------------------------------------------------------
    # Core Parse Operations
    # ---------------------------------------------------------------

    def parse_file(self, file_path: str) -> bool:
        """Parse a single file and update CCG."""
        try:
            file_path = Path(file_path)
            if not file_path.exists():
                logger.error(f"File not found: {file_path}")
                return False
            
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
            
            tree = self.parser.parse(bytes(code, 'utf8'))
            root_node = tree.root_node
            
            self._extract_imports(root_node, str(file_path), code)
            self._extract_classes(root_node, str(file_path), code)
            self._extract_functions(root_node, str(file_path), code)
            
            self.ccg.files_analyzed.add(str(file_path))
            logger.info(f"Successfully parsed: {file_path}")
            return True
        
        except Exception as e:
            logger.error(f"Error parsing {file_path}: {e}")
            return False
    
    def parse_directory(self, dir_path: str, extensions: List[str] = ['.py']) -> int:
        """Parse all files in a directory recursively."""
        dir_path = Path(dir_path)
        parsed_count = 0
        
        for ext in extensions:
            for file_path in dir_path.rglob(f'*{ext}'):
                if any(part.startswith('.') or part in ['__pycache__', 'venv', 'node_modules'] 
                       for part in file_path.parts):
                    continue
                if self.parse_file(str(file_path)):
                    parsed_count += 1
        
        logger.info(f"Parsed {parsed_count} files in {dir_path}")
        return parsed_count
    
    # ---------------------------------------------------------------
    # Extraction Helpers
    # ---------------------------------------------------------------

    def _get_node_text(self, node: Node, code: str) -> str:
        return code[node.start_byte:node.end_byte]
    
    def _extract_docstring(self, node: Node, code: str) -> Optional[str]:
        for child in node.children:
            if child.type == 'expression_statement':
                for expr_child in child.children:
                    if expr_child.type == 'string':
                        doc = self._get_node_text(expr_child, code)
                        return doc.strip('"""').strip("'''").strip('"').strip("'").strip()
        return None

    def _extract_imports(self, root_node: Node, file_path: str, code: str):
        query_str = """
        (import_statement) @import
        (import_from_statement) @from_import
        """
        query = self.python_language.query(query_str)
        captures = query.captures(root_node)
        
        for node, capture_name in captures:
            if capture_name == 'import':
                for child in node.children:
                    if child.type == 'dotted_name':
                        module = self._get_node_text(child, code)
                        self.ccg.imports.append(
                            ImportInfo(module=module, is_from_import=False, file_path=file_path)
                        )
            elif capture_name == 'from_import':
                module, names = None, []
                for child in node.children:
                    if child.type == 'dotted_name' and not module:
                        module = self._get_node_text(child, code)
                    elif child.type == 'identifier':
                        names.append(self._get_node_text(child, code))
                if module:
                    self.ccg.imports.append(
                        ImportInfo(module=module, names=names, is_from_import=True, file_path=file_path)
                    )

    def _extract_classes(self, root_node: Node, file_path: str, code: str):
        """Extract class definitions and their methods."""
        query_str = "(class_definition) @class"
        query = self.python_language.query(query_str)
        captures = query.captures(root_node)

        for node, _ in captures:
            class_name, base_classes, decorators, methods = None, [], [], []

            for child in node.children:
                if child.type == 'identifier':
                    class_name = self._get_node_text(child, code)
                    break
            if not class_name:
                continue

            # Base classes
            for child in node.children:
                if child.type == 'argument_list':
                    for arg in child.children:
                        if arg.type == 'identifier':
                            base_classes.append(self._get_node_text(arg, code))

            # Decorators
            for child in node.children:
                if child.type == 'decorator':
                    decorators.append(self._get_node_text(child, code))

            # Docstring
            docstring = self._extract_docstring(node, code)

            # Parse methods inside class
            for child in node.children:
                if child.type == 'block':
                    for block_child in child.children:
                        if block_child.type == 'function_definition':
                            self._extract_functions(block_child, file_path, code, class_name)
                            for sub in block_child.children:
                                if sub.type == 'identifier':
                                    methods.append(self._get_node_text(sub, code))
                                    break

            cls = ClassInfo(
                name=class_name,
                file_path=file_path,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                docstring=docstring,
                base_classes=base_classes,
                methods=methods,
                decorators=decorators,
            )
            self.ccg.add_class(cls)

    def _extract_functions(self, root_node: Node, file_path: str, code: str, class_name: Optional[str] = None):
        """Extract function or method definitions."""
        query_str = "(function_definition) @function"
        query = self.python_language.query(query_str)
        captures = query.captures(root_node)

        for node, _ in captures:
            func_name, parameters, decorators, calls = None, [], [], set()
            is_async = any(c.type == 'async' for c in node.children)

            for c in node.children:
                if c.type == 'identifier':
                    func_name = self._get_node_text(c, code)
                    break
            if not func_name:
                continue

            # Parameters
            for c in node.children:
                if c.type == 'parameters':
                    for pc in c.children:
                        if pc.type in ('identifier', 'typed_parameter'):
                            name = self._get_node_text(pc, code).replace(':', '').strip()
                            if name not in ('self', 'cls'):
                                parameters.append(name)

            # Decorators
            prev = node.prev_sibling
            while prev and prev.type == 'decorator':
                decorators.insert(0, self._get_node_text(prev, code))
                prev = prev.prev_sibling

            docstring = self._extract_docstring(node, code)
            calls = self._extract_function_calls(node, code)

            func = FunctionInfo(
                name=func_name,
                file_path=file_path,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                parameters=parameters,
                docstring=docstring,
                calls=calls,
                decorators=decorators,
                is_async=is_async,
                is_method=bool(class_name),
                class_name=class_name,
            )
            self.ccg.add_function(func)

    def _extract_function_calls(self, node: Node, code: str) -> Set[str]:
        calls = set()
        query_str = "(call) @call"
        query = self.python_language.query(query_str)
        captures = query.captures(node)

        for call_node, _ in captures:
            for child in call_node.children:
                if child.type == 'identifier':
                    calls.add(self._get_node_text(child, code))
                    break
                elif child.type == 'attribute':
                    attr_text = self._get_node_text(child, code)
                    if '.' in attr_text:
                        method_name = attr_text.split('.')[-1]
                        calls.add(method_name)
        return calls

    # ---------------------------------------------------------------
    # Query and Export
    # ---------------------------------------------------------------

    def get_ccg(self) -> CodeContextGraph:
        return self.ccg
    
    def query_functions_calling(self, function_name: str) -> List[FunctionInfo]:
        return self.ccg.get_function_calls(function_name)
    
    def query_class_hierarchy(self, class_name: str) -> Dict[str, List[str]]:
        return self.ccg.get_class_hierarchy(class_name)
    
    def export_to_dict(self) -> Dict:
        return {
            "functions": {
                key: {
                    "name": func.name,
                    "file_path": func.file_path,
                    "start_line": func.start_line,
                    "end_line": func.end_line,
                    "parameters": func.parameters,
                    "docstring": func.docstring,
                    "calls": list(func.calls),
                    "is_async": func.is_async,
                    "is_method": func.is_method,
                    "class_name": func.class_name,
                }
                for key, func in self.ccg.functions.items()
            },
            "classes": {
                key: {
                    "name": cls.name,
                    "file_path": cls.file_path,
                    "start_line": cls.start_line,
                    "end_line": cls.end_line,
                    "docstring": cls.docstring,
                    "base_classes": cls.base_classes,
                    "methods": cls.methods,
                }
                for key, cls in self.ccg.classes.items()
            },
            "stats": self.ccg.get_stats(),
        }
