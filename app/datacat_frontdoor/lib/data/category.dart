import 'package:flutter/material.dart';

import 'models.dart';

/// 상황 분류 기획의 상위 분류 10종을 앱 화면용으로 옮긴 것.
///
/// 서버가 `mainCategory`를 보내면 그것을 그대로 쓰고,
/// 아직 없으면 `eventType` → `purpose` 순서로 가장 가까운 분류를 추정한다.
enum VisitCategory {
  packageOnly('물품 도착', Icons.inventory_2_outlined, Color(0xFFB07A3B)),
  delivery('배송', Icons.local_shipping_outlined, Color(0xFF1F7A68)),
  pickup('수거', Icons.move_up_outlined, Color(0xFF6D7A2E)),
  personal('개인 방문', Icons.waving_hand_outlined, Color(0xFF3A6DB5)),
  service('작업 방문', Icons.handyman_outlined, Color(0xFF6A58A6)),
  emergency('공공·긴급', Icons.emergency_outlined, Color(0xFFC7433A)),
  sales('영업·홍보', Icons.campaign_outlined, Color(0xFF8B7A6B)),
  wrongVisit('잘못 방문', Icons.wrong_location_outlined, Color(0xFF7B8490)),
  safety('안전 확인', Icons.shield_outlined, Color(0xFFCF6B24)),
  unknown('기타', Icons.help_outline, Color(0xFF8D8F94));

  const VisitCategory(this.label, this.icon, this.tone);

  final String label;
  final IconData icon;

  /// 라이트 테마 기준 색. 다크 테마에서는 [Palette.tone]이 밝기를 올려 쓴다.
  final Color tone;

  /// 배송 탭에 묶이는 분류
  bool get isDeliveryLike =>
      this == packageOnly || this == delivery || this == pickup;

  static VisitCategory of(VisitEvent e) {
    final fromMain = _fromMain(e.mainCategory);
    if (fromMain != null) return fromMain;

    switch (e.eventType) {
      case 'UNATTENDED_DELIVERY':
        return packageOnly;
      case 'CAMERA_BLOCKED':
        return safety;
      case 'VISITOR_TIMEOUT' || 'NO_VISITOR':
        return unknown;
    }

    // 명세 v1.5 7.6의 용건 9종. v1.4 이전 값(INSPECTION, VISIT, ETC)도 그대로 읽는다.
    return switch (e.purpose) {
      'PUBLIC_EMERGENCY' => emergency,
      'SAFETY_REVIEW' => safety,
      'PICKUP' => pickup,
      'WRONG_VISIT' => wrongVisit,
      'DELIVERY' => delivery,
      'SERVICE_VISIT' || 'INSPECTION' => service,
      'PERSONAL_VISIT' || 'VISIT' => personal,
      'SOLICITATION' => sales,
      _ => unknown,
    };
  }

  static VisitCategory? _fromMain(String? raw) {
    if (raw == null) return null;
    final key = raw.replaceAll(RegExp(r'[\s·・_\-]'), '').toUpperCase();
    return _aliases[key];
  }

  static final Map<String, VisitCategory> _aliases = {
    for (final entry in <VisitCategory, List<String>>{
      packageOnly: ['PACKAGE_ONLY', '물품만있음', '물품도착'],
      delivery: ['DELIVERY', '배송'],
      pickup: ['PICKUP', '수거'],
      personal: ['PERSONAL_VISIT', 'PERSONAL', '개인방문'],
      service: ['SERVICE_VISIT', 'SERVICE', 'WORK_VISIT', '작업방문'],
      emergency: ['PUBLIC_EMERGENCY', 'EMERGENCY', '공공긴급방문', '공공긴급'],
      sales: ['SOLICITATION', 'SALES_PROMOTION', 'SALES', '영업홍보방문', '영업홍보'],
      wrongVisit: ['WRONG_VISIT', '잘못방문'],
      safety: ['SAFETY_REVIEW', 'SAFETY_CHECK', 'SAFETY', '안전확인필요', '안전확인'],
      unknown: ['UNKNOWN', 'ETC', '기타판단불가', '기타'],
    }.entries)
      for (final alias in entry.value)
        alias.replaceAll('_', ''): entry.key,
  };
}

/// 현관 그림에 무엇을 그릴지 (스냅샷이 없을 때 대신 보여준다)
enum DoorScene { empty, package, person, personWithPackage }

extension VisitEventView on VisitEvent {
  VisitCategory get category => VisitCategory.of(this);

  /// 현관 기기 쪽 문제로 응대가 끝까지 가지 못한 방문 (명세 v1.6.1 6.4·6.3).
  /// Pi의 DEVICE_CANCELLED, 서버의 120초 자동 만료, 이미지·음성 분석 동시 실패가 여기에 해당한다.
  /// 서버는 이때 status를 COMPLETED로 두고 responsePolicy·processingStatus로만 알려 준다.
  bool get deviceTrouble =>
      responsePolicy == '장애 안내' || processingStatus == '단말 확인 필요';

  /// 안내 음성이 나가기 전에 방문객이 떠남 (Pi의 /end reason VISITOR_LEFT → 서버 reason "안내 전 이탈")
  bool get leftBeforeGreeting =>
      eventType == 'VISITOR_TIMEOUT' && !deviceTrouble && (reason ?? '').contains('안내 전 이탈');

  /// 안내 음성이 나간 뒤 아무 말 없이 떠남 (/end reason TIMEOUT)
  bool get visitorLeftSilently =>
      eventType == 'VISITOR_TIMEOUT' && !deviceTrouble && !leftBeforeGreeting;

  /// 사람·물품이 없어 안내 음성 없이 기록만 남긴 감지 (판정표 A4 카메라 가림, A5 사람 없음)
  bool get cameraBlocked => eventType == 'CAMERA_BLOCKED';
  bool get noVisitorSeen => eventType == 'NO_VISITOR';

  bool get isUrgent =>
      category == VisitCategory.emergency ||
      responsePolicy == 'EMERGENCY_ALERT' ||
      responsePolicy == '긴급 알림';

  /// 사용자가 한 번 들여다봐야 하는 기록
  bool get needsAttention =>
      needsReview ||
      deviceTrouble ||
      isUrgent ||
      category == VisitCategory.safety ||
      status == EventStatus.failed;

  /// 목록과 상세 화면의 제목. 요약이 있으면 요약, 없으면 상황을 설명하는 문장.
  String get headline {
    if (hasSummary) return summary!.trim();
    if (status == EventStatus.failed) return '처리하지 못한 방문';
    if (status == EventStatus.waitingAudio) return '방문객의 말을 듣는 중';
    if (deviceTrouble) return '현관 기기 확인이 필요한 방문';
    if (leftBeforeGreeting) return '안내 전에 떠난 방문객';
    if (visitorLeftSilently) return '용건 없이 떠난 방문객';
    if (cameraBlocked) return '카메라가 가려져 확인하지 못했어요';
    if (noVisitorSeen) return '현관 앞에 사람이 없었어요';
    if (category == VisitCategory.packageOnly) return '문 앞에 물품이 놓였어요';
    return '용건이 기록되지 않은 방문';
  }

  DoorScene get scene {
    if (deviceTrouble && category == VisitCategory.packageOnly) {
      return DoorScene.package;
    }
    if (status == EventStatus.failed ||
        deviceTrouble ||
        leftBeforeGreeting ||
        visitorLeftSilently ||
        cameraBlocked ||
        noVisitorSeen) {
      return DoorScene.empty;
    }
    return switch (category) {
      VisitCategory.packageOnly => DoorScene.package,
      VisitCategory.delivery || VisitCategory.pickup =>
        DoorScene.personWithPackage,
      _ => DoorScene.person,
    };
  }
}
