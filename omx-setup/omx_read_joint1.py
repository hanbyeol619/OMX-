import sys

from dynamixel_sdk import COMM_SUCCESS, PacketHandler, PortHandler

port = PortHandler(
    '/dev/serial/by-id/usb-ROBOTIS_OpenRB-150_200FF3E250323952582E3120FF050820-if00'
)
packet = PacketHandler(2.0)
motor_ids = [int(arg) for arg in sys.argv[1:]] or [11]

if not port.setBaudRate(1_000_000):
    raise SystemExit('Unable to open OMX-F serial port at 1 Mbps')

try:
    for motor_id in motor_ids:
        print(f"DYNAMIXEL ID {motor_id}")
        for name, address, read in [
            ('Hardware Error Status', 70, packet.read1ByteTxRx),
            ('Present Input Voltage', 144, packet.read2ByteTxRx),
            ('Min Voltage Limit', 34, packet.read2ByteTxRx),
            ('Max Voltage Limit', 32, packet.read2ByteTxRx),
            ('Torque Enable', 64, packet.read1ByteTxRx),
            ('Goal Position', 116, packet.read4ByteTxRx),
            ('Present Position', 132, packet.read4ByteTxRx),
        ]:
            value, result, status = read(port, motor_id, address)
            if result != COMM_SUCCESS:
                print(f'{name}: {packet.getTxRxResult(result)}')
                continue
            if address in (116, 132) and value >= 2**31:
                value -= 2**32
            reading = f'{value / 10:.1f} V' if address in (32, 34, 144) else str(value)
            print(f'{name}: {reading} (packet status: 0x{status:02x})')
finally:
    port.closePort()
