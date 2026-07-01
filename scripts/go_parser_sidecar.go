package main

import (
	"encoding/json"
	"go/ast"
	"go/parser"
	"go/token"
	"fmt"
	"os"
	"strings"
)

type FuncInfo struct {
	Name      string `json:"name"`
	StartLine int    `json:"start_line"`
	EndLine   int    `json:"end_line"`
	Signature string `json:"signature"`
	Body      string `json:"body"`
}

func buildSignature(fset *token.FileSet, fd *ast.FuncDecl) string {
	var sb strings.Builder
	sb.WriteString("func ")

	// Receiver (if method)
	if fd.Recv != nil && len(fd.Recv.List) > 0 {
		field := fd.Recv.List[0]
		sb.WriteString("(")
		if len(field.Names) > 0 {
			sb.WriteString(field.Names[0].Name)
			sb.WriteString(" ")
		}
		sb.WriteString(formatExpr(field.Type))
		sb.WriteString(") ")
	}

	// Function name
	sb.WriteString(fd.Name.Name)

	// Parameters
	sb.WriteString("(")
	if fd.Type.Params != nil {
		params := formatFieldList(fd.Type.Params.List)
		sb.WriteString(strings.Join(params, ", "))
	}
	sb.WriteString(")")

	// Return types
	if fd.Type.Results != nil && len(fd.Type.Results.List) > 0 {
		results := formatFieldList(fd.Type.Results.List)
		if len(results) == 1 {
			sb.WriteString(" ")
			sb.WriteString(results[0])
		} else {
			sb.WriteString(" (")
			sb.WriteString(strings.Join(results, ", "))
			sb.WriteString(")")
		}
	}

	return sb.String()
}

func formatExpr(expr ast.Expr) string {
	switch e := expr.(type) {
	case *ast.Ident:
		return e.Name
	case *ast.StarExpr:
		return "*" + formatExpr(e.X)
	case *ast.SelectorExpr:
		return formatExpr(e.X) + "." + e.Sel.Name
	case *ast.ArrayType:
		return "[]" + formatExpr(e.Elt)
	case *ast.MapType:
		return "map[" + formatExpr(e.Key) + "]" + formatExpr(e.Value)
	case *ast.InterfaceType:
		return "interface{}"
	case *ast.Ellipsis:
		return "..." + formatExpr(e.Elt)
	default:
		return "?"
	}
}

func formatFieldList(fields []*ast.Field) []string {
	var parts []string
	for _, f := range fields {
		typStr := formatExpr(f.Type)
		if len(f.Names) == 0 {
			parts = append(parts, typStr)
		} else {
			for _, name := range f.Names {
				parts = append(parts, name.Name+" "+typStr)
			}
		}
	}
	return parts
}

func extractBody(src []byte, fset *token.FileSet, fd *ast.FuncDecl) string {
	if fd.Body == nil {
		return ""
	}
	start := fset.Position(fd.Body.Lbrace).Offset
	end := fset.Position(fd.Body.Rbrace).Offset + 1
	if end > len(src) {
		end = len(src)
	}
	return string(src[start:end])
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: go_parser_sidecar <file.go>")
		os.Exit(1)
	}

	filepath := os.Args[1]
	src, err := os.ReadFile(filepath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "read error: %v\n", err)
		os.Exit(1)
	}

	fset := token.NewFileSet()
	f, err := parser.ParseFile(fset, filepath, src, 0)
	if err != nil {
		fmt.Fprintf(os.Stderr, "parse error: %v\n", err)
		os.Exit(1)
	}

	var funcs []FuncInfo
	for _, decl := range f.Decls {
		fd, ok := decl.(*ast.FuncDecl)
		if !ok {
			continue
		}
		funcs = append(funcs, FuncInfo{
			Name:      fd.Name.Name,
			StartLine: fset.Position(fd.Pos()).Line,
			EndLine:   fset.Position(fd.End()).Line,
			Signature: buildSignature(fset, fd),
			Body:      extractBody(src, fset, fd),
		})
	}

	if funcs == nil {
		funcs = []FuncInfo{}
	}
	json.NewEncoder(os.Stdout).Encode(funcs)
}
