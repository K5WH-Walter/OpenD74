// Any language. Decompile functions containing the given addresses. Args: out_file addr...
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import java.io.*;
public class DecompAt extends GhidraScript {
    public void run() throws Exception {
        String[] a = getScriptArgs();
        DecompInterface di = new DecompInterface(); di.openProgram(currentProgram);
        try (PrintWriter w = new PrintWriter(a[0])) {
            for (int i = 1; i < a.length; i++) {
                Function f = getFunctionContaining(toAddr(Long.parseLong(a[i], 16)));
                if (f == null) { w.println("// no function at " + a[i]); continue; }
                DecompileResults r = di.decompileFunction(f, 120, monitor);
                w.println("// ===== " + f.getEntryPoint() + " (asked " + a[i] + ")");
                w.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// FAILED: " + r.getErrorMessage());
            }
        }
    }
}
