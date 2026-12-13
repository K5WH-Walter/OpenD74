// Pre-script: add shared-RAM and DDR blocks of a TH-D7x DSP image (file 0x40000 -> 0x80000000, 0x60000 -> 0xC2000000).
// Args: image_file
import ghidra.app.script.GhidraScript;
import ghidra.program.model.mem.*;
import java.nio.file.*;
public class C6kAddBlocks extends GhidraScript {
    public void run() throws Exception {
        byte[] d = Files.readAllBytes(Paths.get(getScriptArgs()[0]));
        Memory m = currentProgram.getMemory();
        MemoryBlock b = m.createInitializedBlock("SHR", toAddr(0x80000000L), 0x20000, (byte)0, monitor, false);
        m.setBytes(b.getStart(), d, 0x40000, 0x20000); b.setPermissions(true, true, true);
        b = m.createInitializedBlock("DDR", toAddr(0xC2000000L), 0xA0000, (byte)0, monitor, false);
        m.setBytes(b.getStart(), d, 0x60000, 0xA0000); b.setPermissions(true, true, true);
        m.getBlock(toAddr(0x11800000L)).setPermissions(true, true, true);
    }
}
