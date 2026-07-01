"""
S0.5 verification: tree-sitter-go binding.
Chạy: python3 scripts/verify_treesitter.py
"""
import sys


def verify_tree_sitter_go() -> bool:
    try:
        import tree_sitter_go as tsg
        from tree_sitter import Language, Parser

        GO_LANGUAGE = Language(tsg.language())
        parser = Parser(GO_LANGUAGE)

        sample_go = b"""
package main

import "fmt"

func Hello(name string) string {
    return fmt.Sprintf("Hello, %s!", name)
}
"""
        tree = parser.parse(sample_go)
        root = tree.root_node

        # Verify: parse không error, có ít nhất 1 function_declaration node
        func_nodes = [
            n for n in root.children
            if n.type == "function_declaration"
        ]

        if tree.root_node.has_error:
            print("FAIL: parse tree has errors")
            return False

        if not func_nodes:
            print("FAIL: no function_declaration node found")
            return False

        print(f"PASS: tree-sitter-go OK")
        print(f"  root type     : {root.type}")
        print(f"  func nodes    : {len(func_nodes)}")
        print(f"  first func    : {func_nodes[0].child_by_field_name('name').text.decode()}")
        return True

    except ImportError as e:
        print(f"FAIL: import error — {e}")
        return False
    except Exception as e:
        print(f"FAIL: unexpected error — {e}")
        return False


if __name__ == "__main__":
    ok = verify_tree_sitter_go()
    sys.exit(0 if ok else 1)
