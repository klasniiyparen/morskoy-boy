import UIKit
import WebKit
import CoreBluetooth

final class FleetBLE: NSObject, CBCentralManagerDelegate, CBPeripheralManagerDelegate, CBPeripheralDelegate {
    let service = CBUUID(string: "A0F10001-1DE3-4C60-9C4C-ACF1EE71B001")
    let dataID = CBUUID(string: "A0F10002-1DE3-4C60-9C4C-ACF1EE71B001")
    var central: CBCentralManager?, manager: CBPeripheralManager?
    var peers: [UUID:CBPeripheral] = [:]
    var peer: CBPeripheral?, subscriber: CBCentral?, characteristic: CBCharacteristic?, advertised: CBMutableCharacteristic?
    var role = "", connected = false, writing = false
    var buffer = Data(), queue: [Data] = []
    var emit: (([String:Any])->Void)?
    func event(_ type: String, _ msg: String = "") { emit?(["type":type,"message":msg]) }
    func start(_ mode: String) {
        stop(); role = mode
        if mode == "host" { manager = CBPeripheralManager(delegate:self,queue:nil) }
        else { central = CBCentralManager(delegate:self,queue:nil) }
    }
    func stop() {
        role = ""; connected = false
        central?.stopScan(); if let p = peer { central?.cancelPeripheralConnection(p) }
        manager?.stopAdvertising(); manager?.removeAllServices()
        central=nil; manager=nil; peer=nil; subscriber=nil; characteristic=nil; advertised=nil
        peers.removeAll(); buffer.removeAll(); queue.removeAll(); writing=false
    }
    func fail(_ message: String) { stop(); event("error",message) }
    func centralManagerDidUpdateState(_ c: CBCentralManager) {
        guard c === central, role == "guest" else { return }
        if c.state == .poweredOn { c.scanForPeripherals(withServices:[service]); event("status","Поиск игроков…") }
        else if c.state != .unknown && c.state != .resetting { fail("Включите Bluetooth и разрешите доступ.") }
    }
    func centralManager(_ c: CBCentralManager, didDiscover p: CBPeripheral, advertisementData: [String:Any], rssi RSSI: NSNumber) {
        guard c === central, peer == nil else { return }; peers[p.identifier]=p
        emit?(["type":"device","id":p.identifier.uuidString,"name":(advertisementData[CBAdvertisementDataLocalNameKey] as? String) ?? p.name ?? "World Fleet"])
    }
    func connect(_ id: String) {
        guard role == "guest", peer == nil, let uuid=UUID(uuidString:id),let p=peers[uuid] else { return }
        central?.stopScan(); peer=p; p.delegate=self; central?.connect(p)
    }
    func centralManager(_ c: CBCentralManager,didConnect p: CBPeripheral) { if c === central && p === peer { p.discoverServices([service]) } }
    func centralManager(_ c: CBCentralManager,didFailToConnect p: CBPeripheral,error: Error?) { if c === central { fail("Не удалось подключиться.") } }
    func centralManager(_ c: CBCentralManager,didDisconnectPeripheral p: CBPeripheral,error: Error?) { if c === central { stop(); event("disconnected","Связь потеряна.") } }
    func peripheral(_ p: CBPeripheral,didDiscoverServices error: Error?) {
        guard p === peer else { return }; guard error == nil, let s=p.services?.first(where:{$0.uuid==service}) else { fail("Сервис не найден."); return }; p.discoverCharacteristics([dataID],for:s)
    }
    func peripheral(_ p: CBPeripheral,didDiscoverCharacteristicsFor s: CBService,error: Error?) {
        guard p === peer else { return }; guard error == nil, let c=s.characteristics?.first(where:{$0.uuid==dataID}) else { fail("Несовместимая игра.");return }; characteristic=c; p.setNotifyValue(true,for:c)
    }
    func peripheral(_ p: CBPeripheral,didUpdateNotificationStateFor c: CBCharacteristic,error: Error?) {
        guard p === peer,c.uuid==dataID else { return }; guard error == nil,c.isNotifying else { fail("Не удалось открыть защищённый канал.");return }
        if !connected { connected=true;event("connected") }
    }
    func peripheral(_ p: CBPeripheral,didUpdateValueFor c: CBCharacteristic,error: Error?) {
        guard p === peer,c.uuid==dataID else { return };if error != nil { fail("Ошибка данных.");return };if let d=c.value { receive(d) }
    }
    func peripheral(_ p: CBPeripheral,didWriteValueFor c: CBCharacteristic,error: Error?) {
        guard p === peer,c.uuid==dataID else { return };writing=false;if error != nil { fail("Ошибка отправки.");return };pump()
    }
    func peripheralManagerDidUpdateState(_ m: CBPeripheralManager) {
        guard m === manager,role=="host" else { return }
        if m.state == .poweredOn {
            let c=CBMutableCharacteristic(type:dataID,properties:[.write,.notify,.notifyEncryptionRequired],value:nil,permissions:[.writeable,.writeEncryptionRequired]);advertised=c
            let s=CBMutableService(type:service,primary:true);s.characteristics=[c];m.add(s)
        } else if m.state != .unknown && m.state != .resetting { fail("Включите Bluetooth и разрешите доступ.") }
    }
    func peripheralManager(_ m: CBPeripheralManager,didAdd s: CBService,error: Error?) {
        guard m === manager else { return };guard error==nil else { fail("Ошибка сервиса.");return }
        m.startAdvertising([CBAdvertisementDataServiceUUIDsKey:[service],CBAdvertisementDataLocalNameKey:"World Fleet"])
    }
    func peripheralManagerDidStartAdvertising(_ m: CBPeripheralManager,error: Error?) {
        guard m === manager else { return };if error != nil { fail("Ошибка создания комнаты.") } else { event("status","Комната создана. Второй игрок нажимает «Найти игрока».") }
    }
    func peripheralManager(_ m: CBPeripheralManager,central c: CBCentral,didSubscribeTo ch: CBCharacteristic) {
        guard m === manager,ch.uuid==dataID,subscriber==nil else { return };subscriber=c;m.stopAdvertising();connected=true;event("connected")
    }
    func peripheralManager(_ m: CBPeripheralManager,central c: CBCentral,didUnsubscribeFrom ch: CBCharacteristic) {
        guard m === manager,c.identifier==subscriber?.identifier else { return };stop();event("disconnected","Игрок отключился.")
    }
    func peripheralManager(_ m: CBPeripheralManager,didReceiveWrite requests: [CBATTRequest]) {
        guard m === manager,let first=requests.first else { return }
        guard connected,requests.allSatisfy({$0.central.identifier==subscriber?.identifier && $0.characteristic.uuid==dataID && $0.offset==0 && $0.value != nil}) else { m.respond(to:first,withResult:.writeNotPermitted);return }
        m.respond(to:first,withResult:.success);for req in requests { if let d=req.value { receive(d) } }
    }
    func peripheralManagerIsReady(toUpdateSubscribers m: CBPeripheralManager) { if m === manager { pump() } }
    func send(_ text: String) {
        guard connected,let d=(text+"\n").data(using:.utf8),d.count<=32768 else { return }
        guard queue.count+(d.count+19)/20<4096 else { fail("Очередь переполнена.");return }
        for i in stride(from:0,to:d.count,by:20) { queue.append(d.subdata(in:i..<min(i+20,d.count))) };pump()
    }
    func pump() {
        guard connected else { return }
        if role=="guest" { guard !writing,!queue.isEmpty,let p=peer,let c=characteristic else { return };writing=true;p.writeValue(queue.removeFirst(),for:c,type:.withResponse) }
        else if let m=manager,let c=advertised,let s=subscriber { while let d=queue.first { if !m.updateValue(d,for:c,onSubscribedCentrals:[s]) { return };queue.removeFirst() } }
    }
    func receive(_ d: Data) {
        guard connected else { return };buffer.append(d)
        while let i=buffer.firstIndex(of:10) { let frame=buffer.prefix(upTo:i);guard frame.count<=32768 else { fail("Некорректный пакет.");return };let text=String(data:frame,encoding:.utf8);buffer.removeSubrange(...i);if let text=text { emit?(["type":"message","data":text]) } }
        if buffer.count>32768 { fail("Некорректный пакет.") }
    }
}
final class FleetController: UIViewController, WKScriptMessageHandler, WKNavigationDelegate {
    var web: WKWebView!
    let ble=FleetBLE()
    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { .landscape }
    override var prefersStatusBarHidden: Bool { true }
    override func viewDidLoad() {
        super.viewDidLoad()
        let c=WKWebViewConfiguration();c.userContentController.add(self,name:"fleetBLE");web=WKWebView(frame:.zero,configuration:c);web.navigationDelegate=self
        web.scrollView.isScrollEnabled=false;web.scrollView.contentInsetAdjustmentBehavior = .never;web.isOpaque=false;view.backgroundColor=UIColor(red:0.01,green:0.07,blue:0.11,alpha:1)
        view.addSubview(web);web.translatesAutoresizingMaskIntoConstraints=false
        let safe=view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([web.leadingAnchor.constraint(equalTo:safe.leadingAnchor),web.trailingAnchor.constraint(equalTo:safe.trailingAnchor),web.topAnchor.constraint(equalTo:safe.topAnchor),web.bottomAnchor.constraint(equalTo:safe.bottomAnchor)])
        ble.emit={ [weak self] event in guard let d=try? JSONSerialization.data(withJSONObject:event),let json=String(data:d,encoding:.utf8) else { return };self?.web.evaluateJavaScript("window.fleetBLEEvent && window.fleetBLEEvent("+json+")") }
        if let f=Bundle.main.url(forResource:"index",withExtension:"html",subdirectory:"Assets") { web.loadFileURL(f,allowingReadAccessTo:f.deletingLastPathComponent()) }
    }
    func userContentController(_ c: WKUserContentController,didReceive message: WKScriptMessage) {
        guard message.name=="fleetBLE",message.frameInfo.isMainFrame,message.frameInfo.request.url?.isFileURL==true,let body=message.body as? [String:Any],let a=body["action"] as? String else { return }
        switch a { case "host","guest":ble.start(a);case "connect":if let id=body["id"] as? String { ble.connect(id) };case "send":if let d=body["data"] as? String { ble.send(d) };case "stop":ble.stop();default:break }
    }
    func webView(_ webView: WKWebView,decidePolicyFor navigationAction: WKNavigationAction,decisionHandler: @escaping (WKNavigationActionPolicy)->Void) { decisionHandler(navigationAction.request.url?.isFileURL==true ? .allow:.cancel) }
}
@main final class AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?
    func application(_ application: UIApplication,didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey:Any]?=nil)->Bool { window=UIWindow(frame:UIScreen.main.bounds);window?.rootViewController=FleetController();window?.makeKeyAndVisible();return true }
}
