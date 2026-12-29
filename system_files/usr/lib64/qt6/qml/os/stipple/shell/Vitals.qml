pragma Singleton
import QtQuick
import org.kde.ksysguard.sensors as Sensors
import org.kde.plasma.private.battery as Power

// Processor, memory, graphics and battery, all from 0 to 1.
QtObject {
    id: vitals
    readonly property real cpu: share(cpuSensor.value)
    readonly property real ram: share(ramSensor.value)
    readonly property real gpu: share(gpuSensor.value)
    readonly property bool hasGpu: gpuSensor.status === Sensors.Sensor.Ready && gpuSensor.value !== undefined
    readonly property bool hasBattery: battery.hasInternalBatteries && battery.hasCumulative
    readonly property real battery01: battery.percent / 100
    readonly property bool charging: battery.pluggedIn
    readonly property int uptime: Number(uptimeSensor.value) || 0

    function share(v) { return Math.max(0, Math.min(1, (Number(v) || 0) / 100)) }
    function percent(v) { return Math.round(v * 100) + "%" }

    readonly property var cpuSensor: Sensors.Sensor { sensorId: "cpu/all/usage"; updateRateLimit: 2000 }
    readonly property var ramSensor: Sensors.Sensor { sensorId: "memory/physical/usedPercent"; updateRateLimit: 2000 }
    readonly property var gpuSensor: Sensors.Sensor { sensorId: "gpu/all/usage"; updateRateLimit: 2000 }
    readonly property var uptimeSensor: Sensors.Sensor { sensorId: "os/system/uptime"; updateRateLimit: 30000 }
    readonly property var battery: Power.BatteryControlModel {}
}
