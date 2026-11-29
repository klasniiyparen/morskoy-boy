# Bluetooth iOS prototype (1.0)

CoreBluetooth GATT central/peripheral, WKWebView. One phone hosts, one joins. Keep both apps foreground. Bluetooth matches do not require a profile or use Supabase; no XP/rating. Guest receives only sunk enemy ships and shot results; host is trusted. Disconnect ends the match.

On a Mac with Xcode and XcodeGen, run `python3 ios/prepare_assets.py`, then `cd ios && xcodegen generate`. Open WorldFleet.xcodeproj and set your signing team, then install on two iPhones. Unsigned simulator build is not a device installation. Test on real phones with Wi-Fi disabled, airplane mode plus Bluetooth enabled, pairing, placement, hit/miss, victory, and disconnect. Native wrapper is a prototype; online features and Android interoperability are not verified. The existing website and RuStore submission remain separate. No profile tokens transmitted.
