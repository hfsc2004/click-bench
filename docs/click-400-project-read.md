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

A narrower offline follow-up is to trace the two service call sites back to their offset progression and destination writes. That can explain how the service assembles a backup before hardware is available.
