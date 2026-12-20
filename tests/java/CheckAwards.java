import javassist.*;
import javassist.expr.*;
import selfsts.bridge.LocalAwards;

// Offline test. Never initialize game classes or talk to Steam.
public class CheckAwards {
    public static void main(String[] args) throws Exception {
        CtClass type = ClassPool.getDefault().get("com.megacrit.cardcrawl.unlock.UnlockTracker");
        CtMethod method = type.getDeclaredMethod("unlockAchievement");
        method.instrument(LocalAwards.instrument());
        final java.util.Set<String> seen = new java.util.HashSet<>();
        method.instrument(new ExprEditor() {
            public void edit(FieldAccess f) { seen.add(f.getFieldName()); }
            public void edit(MethodCall m) { seen.add(m.getMethodName()); }
        });
        boolean enabled = args[0].equals("1");
        if (seen.contains("isModded") == enabled || seen.contains("isStandardRun") == enabled
            || !seen.contains("unlockAchievement") || !seen.contains("isShowBuild")
            || enabled && !(seen.contains("isTrial") && seen.contains("isDailyRun")))
            throw new AssertionError(seen.toString());
        System.out.println("PASS: " + type.toBytecode().length + " bytes");
    }
}
