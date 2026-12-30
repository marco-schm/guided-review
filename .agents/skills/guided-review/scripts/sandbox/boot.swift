import Foundation
import Virtualization

final class Monitor: NSObject, VZVirtualMachineDelegate {
    func guestDidStop(_ virtualMachine: VZVirtualMachine) { exit(0) }
    func virtualMachine(_ virtualMachine: VZVirtualMachine, didStopWithError error: Error) {
        fputs("Guest stopped unexpectedly\n", stderr)
        exit(1)
    }
}

let interactive = CommandLine.arguments.count == 5 && CommandLine.arguments[4] == "--live"
guard (CommandLine.arguments.count == 4 || interactive), VZVirtualMachine.isSupported,
      let memory = UInt64(CommandLine.arguments[3]), [768, 3072].contains(memory) else { exit(2) }
let config = VZVirtualMachineConfiguration()
let boot = VZLinuxBootLoader(kernelURL: URL(fileURLWithPath: CommandLine.arguments[1]))
boot.initialRamdiskURL = URL(fileURLWithPath: CommandLine.arguments[2])
boot.commandLine = "console=hvc0 panic=0 quiet rootfstype=ramfs rdinit=/init"
config.bootLoader = boot
config.cpuCount = 1
config.memorySize = memory * 1024 * 1024
config.entropyDevices = [VZVirtioEntropyDeviceConfiguration()]
let serial = VZVirtioConsoleDeviceSerialPortConfiguration()
serial.attachment = VZFileHandleSerialPortAttachment(fileHandleForReading: interactive ? .standardInput : nil,
                                                    fileHandleForWriting: .standardOutput)
config.serialPorts = [serial]
config.networkDevices = []
config.storageDevices = []
config.directorySharingDevices = []
config.socketDevices = []
try config.validate()
let vm = VZVirtualMachine(configuration: config)
let monitor = Monitor()
vm.delegate = monitor
vm.start { result in
    if case .failure(let error) = result {
        fputs("VM startup failed: \(error)\n", stderr)
        exit(1)
    }
}
DispatchQueue.main.asyncAfter(deadline: .now() + (interactive ? 930 : 15)) { exit(124) }
dispatchMain()
