import Foundation
import Virtualization

final class Monitor: NSObject, VZVirtualMachineDelegate {
    func guestDidStop(_ virtualMachine: VZVirtualMachine) { exit(0) }
    func virtualMachine(_ virtualMachine: VZVirtualMachine, didStopWithError error: Error) {
        fputs("Guest stopped unexpectedly\n", stderr)
        exit(1)
    }
}

guard CommandLine.arguments.count == 3, VZVirtualMachine.isSupported else { exit(2) }
let config = VZVirtualMachineConfiguration()
let boot = VZLinuxBootLoader(kernelURL: URL(fileURLWithPath: CommandLine.arguments[1]))
boot.initialRamdiskURL = URL(fileURLWithPath: CommandLine.arguments[2])
boot.commandLine = "console=hvc0 panic=0 quiet rdinit=/init"
config.bootLoader = boot
config.cpuCount = 1
config.memorySize = 768 * 1024 * 1024
config.entropyDevices = [VZVirtioEntropyDeviceConfiguration()]
let serial = VZVirtioConsoleDeviceSerialPortConfiguration()
serial.attachment = VZFileHandleSerialPortAttachment(fileHandleForReading: nil,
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
DispatchQueue.main.asyncAfter(deadline: .now() + 15) { exit(124) }
dispatchMain()
