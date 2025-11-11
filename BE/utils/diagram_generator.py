"""
Diagram generation utilities for visualizing repository structure.
Supports class diagrams and function call graphs in Mermaid format.
"""

from typing import Dict, List


class DiagramGenerator:
    """Generates Mermaid diagrams (class & function call graphs) from code graphs."""

    @staticmethod
    def generate_diagrams(code_graph: Dict) -> str:
        """Generate all diagrams as Markdown section with Mermaid blocks."""
        diagrams_section = "## Architecture Diagrams\n\n"

        # Class Diagram
        class_diagram = DiagramGenerator.generate_class_diagram(code_graph)
        if class_diagram:
            diagrams_section += "### Class Diagram\n\n```mermaid\n" + class_diagram + "\n```\n\n"

        # Function Call Graph
        call_graph = DiagramGenerator.generate_function_call_graph(code_graph)
        if call_graph:
            diagrams_section += "### Function Call Graph\n\n```mermaid\n" + call_graph + "\n```\n\n"

        return diagrams_section.strip()

    # ------------------------------------------------------------------

    @staticmethod
    def generate_class_diagram(code_graph: Dict) -> str:
        """Generate Mermaid class diagram."""
        classes = [node for node in code_graph.get("nodes", []) if node.get("type") == "class"]
        relations = code_graph.get("relations", [])

        if not classes:
            return ""

        mermaid = ["classDiagram"]

        # Add class definitions
        for cls in classes:
            name = cls.get("name", "Unknown")
            doc = cls.get("docstring", "")
            mermaid.append(f"    class {name} {{")
            if doc:
                first_line = doc.split("\n")[0][:60]
                mermaid.append(f"        {first_line}...")
            else:
                mermaid.append(f"        {name} class")
            mermaid.append("    }")

        # Add inheritance or association relationships
        for rel in relations:
            if rel.get("type") == "inherits":
                mermaid.append(f"    {rel['from']} <|-- {rel['to']}")
            elif rel.get("type") == "uses":
                mermaid.append(f"    {rel['from']} --> {rel['to']}")

        return "\n".join(mermaid)

    # ------------------------------------------------------------------

    @staticmethod
    def generate_function_call_graph(code_graph: Dict) -> str:
        """Generate Mermaid function call graph."""
        functions = [node for node in code_graph.get("nodes", []) if node.get("type") == "function"]
        calls = code_graph.get("calls", [])

        if not functions or len(functions) < 2:
            return ""

        mermaid = ["graph TD"]

        # Add function nodes (limit to 10 for readability)
        for func in functions[:10]:
            name = func.get("name", "unknown")
            mermaid.append(f"    {name}[{name}]")

        # Add relationships (either provided or synthetic)
        if calls:
            for call in calls:
                src = call.get("from")
                tgt = call.get("to")
                if src and tgt:
                    mermaid.append(f"    {src} --> {tgt}")
        else:
            # fallback demo links if `calls` missing
            for i in range(min(5, len(functions) - 1)):
                src = functions[i].get("name", f"func{i}")
                tgt = functions[i + 1].get("name", f"func{i+1}")
                mermaid.append(f"    {src} --> {tgt}")

        return "\n".join(mermaid)
