# CLICK 4.00 connection and project reads

Static inspection of the installed 32-bit Windows binaries identifies a service that coordinates a project read, a library that reads chunks, and a separate transport routine. This gives ClickBench a starting point for an authorized backup over USB. The observations below have not been verified on a controller.

Locations are hexadecimal relative virtual addresses (RVAs). For this build, add 0x00400000 for CLICK.exe and 0x10000000 for either DLL to obtain the preferred virtual address used by GNU objdump. Compare hashes before using these locations with another installation.

| File | SHA-256 |
| --- | --- |
| CLICK.exe | bb24efa2e1cb4126f2e150b34a1d5f714ca9663b17d6b98f8b5b14bff589b164 |
| Service.dll | 823a47fea583ad76b51b271b41e3c22c8a396f6d025147f73d6ac33ce5a75f58 |
| CommEx.dll | 38803f60e8495270edda554880bdf833f56b635d1c7b63dc2c10ad401229dcb3 |

## Connection

Service.dll's loader at RVA 0x22a0 resolves CommEx exports by name. It stores CreateComm and Connect in successive slots. CommEx Connect at RVA 0x6d30 uses three stack arguments consistent with a communication object, a settings record and an error output. Several failure paths return false in AL and write a numeric status through the third argument.

The settings record starts with a 32-bit selector. Values 0 and 2 share the path at 0x6de9, which formats a COM port name using the string at 0x16b80. This path reads a port number and serial settings. Value 1 follows a different backend. The serial path is relevant to the CLICK PLUS USB CDC ACM device, but which selector the editor chooses for that device remains unverified.

## Project backup

| Location | Observation |
| --- | --- |
| CLICK.exe 0x158e41 and 0x158f4e | The editor references Service.dll, resolves ReadProject and stores the resulting pointer. |
| Service.dll 0x15100 and 0x15670 | The exported ReadProject forwards five stack arguments to an internal method. That method invokes the fifth argument as a callback, passing the fourth argument and a pointer to a local record at call site 0x15723. The callback's full contract remains unknown. |
| Service.dll 0x2771 | The service separately resolves CommEx.dll's ReadProject into its function table at offset 0x88. |
| Service.dll 0x15950 | A call through that slot requests 16 bytes at offset zero, supplies a destination with capacity 128, tests the boolean result and checks for at least 16 returned bytes before using fields from the result. |
| Service.dll 0x15cf8 | Another call through the same slot supplies a variable offset and length, capacity 256 and two output pointers. The caller pops 32 bytes and compares the returned count with the requested length. |
| CommEx.dll 0xa660 | The lower-level export takes eight stack arguments. Their observed uses are communication context, one-byte selector, 32-bit offset, one-byte request length, destination, capacity, returned length and error output. The meaning of each selector value remains open. |
| CommEx.dll 0xa72b and 0x776f | The chunk reader delegates an internal nine-byte request to a shared exchange function at 0x7540. On the serial branch that function replaces the first byte from transport state before passing the buffer to a backend method. The initial buffer alone is insufficient to identify the bytes ultimately sent over USB. |

The two layers expose different parameter lists under the same export name. The observed signatures do not establish an ABI suitable for calling the DLLs from ClickBench. In particular, construction and lifetime of the communication object still need confirmation.

## Verification target

The most informative trace would start before a normal USB connection and end after **Read Project from PLC** completes and the resulting project is saved. Record the CPU model, CLICK software version and saved project size. A successful trace can establish the USB-specific mode, actual serial framing and the sequence of chunk requests. Compare the reconstructed data with the saved file to identify what the Windows software assembles locally. Keep original captures private if they contain credentials or project data.

## How the service assembles the returned data

The five-argument service operation accepts a list of items. It first probes the items, then streams each item into its own workspace file. A successful item ends with a Windows file copy to the path supplied by the caller. This establishes a file handoff. Whether any particular destination is the final user-visible CKP still depends on what the caller requested.

| Service.dll RVA | Evidence |
| --- | --- |
| 0x157f1–0x15817 | Calls the projectEx workspace creation routine with the wide string `CPR_`. The import name identifies `Workspace::CreateWorkspace`. |
| 0x158d9–0x159f4 | The probe loop advances through caller records in 522-byte strides. It reads two big-endian 32-bit values from bytes 8–11 and 12–15 of a successful 16-byte probe. It retains the pair for the item. The individual field meanings have not been established. |
| 0x15be0–0x15c77 | For each item, the service converts its one-byte selector to decimal text using `_itow_s`, passes that text to `Workspace::MakeFilePath`, and opens the resulting path through an MFC import. The selector comes from offset 520 of the caller record. |
| 0x15c7f–0x15cce | The two retained values are added to obtain the extent for this item. The data pass starts again at offset zero, including the prefix previously probed. A zero extent skips the chunk loop. |
| 0x15cc0–0x15d28 | Each chunk requests the smaller of 200 bytes and the remaining extent. The service checks success and the returned count before passing the buffer and requested count to the same MFC file object. It advances the offset by the requested count. A short return branches to error handling. |
| 0x15e0d–0x15e84 | A callback receives a progress record after a chunk. The loop continues while the updated offset is below the extent. |
| 0x15f17–0x15f7f | The service finishes the workspace file, checks the success flag, then calls the imported `CopyFileW` with the workspace path as source and the current caller record as destination path. Only after a successful copy does it advance to the next item. |

For example, an extent of 450 bytes predicts three data reads at offsets 0, 200 and 400, with lengths 200, 200 and 50. This is an arithmetic check on the disassembly, not a recorded transfer.

For a future capture, retain the item boundaries when comparing the data to files. The 16-byte probes precede the data pass. Concatenating every successful reply would count those probes twice. To establish how this becomes a saved CKP, the next offline target is the caller that fills the list of destination paths and processes the completed files.

## Saved CKP section writers

CLICK.exe contains writers for the same six section tags used by the example project. Each routine below loads the two halves of its eight-byte tag into a local header and passes the buffer and a length of 64 bytes to the file object. RVAs refer to the executable identified above.

| Section tag | Header construction RVA | Offset in EP-MISC-021.ckp (decimal) | Length (bytes) |
| --- | --- | ---: | ---: |
| SC-PRJ | 0x15a25f | 52 | 164 |
| SC-INI | 0x162a8b | 216 | 1394 |
| SC-NICK | 0x166ed3 | 1610 | 3833 |
| SC-DVIEW | 0x16ac1a | 5443 | 1158 |
| SC-SCR | 0x1ab6da | 6601 | 4251 |
| SC-CMORE | 0x162d04 | 10852 | 2304 |

At RVA 0x16fb86 the editor takes the end position before writing a section. In this loop, index 0 dispatches to the project writer, 1 to initialization and 3 to data views. At 0x16fbeb it subtracts the saved position from the new end to compute the length. At 0x16fc03–0x16fc49 it seeks back to the directory, writes the four-byte start and four-byte length, and advances to the next entry. A zero length produces a zero start. Other call sites handle nicknames and C-more.

The bundled example has a 52-byte directory and six contiguous sections ending at byte offset 13156. In every section, bytes 8–15 are identical. Applying the service probe arithmetic there gives 2561 for all six, which disagrees with every directory length. This rules out applying the transfer size rule directly to these saved section headers. The example and the serializer do not establish which transferred item supplies a given section. CLICK.exe also constructs a path ending in `scp.ckp` at RVA 0x1edda0 and references `PLC\Project\scp.bin.zip` at 0x179f6f and 0x19d0fa. Their relationship to the service destination list is still open.

## Windows serial output

CommEx opens the formatted port name through CreateFileW at RVA 0x13146. The serial connection branch retrieves and updates the Windows port settings at 0x6e50 and 0x6ead. The CModbusComm method table installed at 0x6c41 resolves the send call at 0x779d to RVA 0xfe90. That routine selects between framing paths at 0xff6d and reaches WriteFile at 0x103a6. This places another framing step between the internal project request and the COM port. The kernel log from the workstation shows the C2 connection enumerating as a CDC ACM serial device. Identifying the frame used by the connected CPU still requires evidence of the active session settings and bytes.
