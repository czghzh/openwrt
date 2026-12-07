define Device/zte_f7610u
  $(call Device/FitImage)
  DEVICE_VENDOR := ZTE
  DEVICE_MODEL := F7610U / F4610U
  SOC := zx279131
  BLOCKSIZE := 128k
  PAGESIZE := 2048
  KERNEL_IN_UBI := 1
  IMAGES := sysupgrade.bin factory-ubi.bin
  IMAGE/sysupgrade.bin := sysupgrade-tar | append-metadata
  IMAGE/factory-ubi.bin := append-ubi
  DEVICE_PACKAGES += kmod-gpio-button-hotplug kmod-usb3 kmod-usb-dwc3 \
	kmod-usb-storage kmod-usb-storage-uas kmod-usb-ledtrig-usbport \
	kmod-nft-bridge kmod-nf-conntrack-bridge iperf3 \
	kmod-zx279131-xpon airoha-ponctl airoha-pond luci-app-pon \
	htop
endef
TARGET_DEVICES += zte_f7610u

define Device/zte_f7610m0
  $(call Device/FitImage)
  DEVICE_VENDOR := ZTE
  DEVICE_MODEL := F7610M0
  SOC := zx279131
  BLOCKSIZE := 128k
  PAGESIZE := 2048
  KERNEL_IN_UBI := 1
  IMAGES := sysupgrade.bin factory-ubi.bin
  IMAGE/sysupgrade.bin := sysupgrade-tar | append-metadata
  IMAGE/factory-ubi.bin := append-ubi
  DEVICE_PACKAGES += kmod-gpio-button-hotplug \
	kmod-nft-bridge kmod-nf-conntrack-bridge iperf3 \
	kmod-zx279131-xpon airoha-ponctl airoha-pond luci-app-pon \
	htop
endef
TARGET_DEVICES += zte_f7610m0
