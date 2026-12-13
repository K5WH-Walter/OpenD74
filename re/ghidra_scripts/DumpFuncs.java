// Dump functions: entry, body size, callee entries, caller count. Args: out_file
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import java.io.*;
import java.util.*;
public class DumpFuncs extends GhidraScript {
    public void run() throws Exception {
        try (PrintWriter w = new PrintWriter(getScriptArgs()[0])) {
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                StringBuilder sb = new StringBuilder();
                for (Function c : f.getCalledFunctions(monitor)) sb.append(c.getEntryPoint()).append(',');
                w.println(f.getEntryPoint() + " " + f.getBody().getMinAddress() + " " + f.getBody().getMaxAddress() + " " +
                          f.getBody().getNumAddresses() + " " + f.getCallingFunctions(monitor).size() + " " + sb);
            }
        }
    }
}
