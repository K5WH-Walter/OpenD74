// Post-script: seed functions from a list of hex entry addresses, then re-analyze. Args: entries_file
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.*;
import java.nio.file.*;
public class C6kSeed extends GhidraScript {
    public void run() throws Exception {
        int made = 0;
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            l = l.trim(); if (l.isEmpty()) continue;
            Address ad = toAddr(Long.parseLong(l, 16));
            if (getFunctionAt(ad) != null) continue;
            new DisassembleCommand(ad, null, true).applyTo(currentProgram, monitor);
            if (new CreateFunctionCmd(ad).applyTo(currentProgram, monitor)) made++;
        }
        println("seeded functions: " + made);
        analyzeChanges(currentProgram);
        println("total functions: " + currentProgram.getFunctionManager().getFunctionCount());
    }
}
