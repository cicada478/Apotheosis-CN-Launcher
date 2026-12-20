package selfsts.bridge;
import com.google.gson.JsonParser;
public class CheckControls {
 public static void main(String[] args) {
  Advisor.autoplay=false;
  assert Advisor.accept(new JsonParser().parse("{seq:3,auto:false,lines:[[['Hint','dim']]]}"));
  Advisor.toggleHints();
  assert Advisor.panel().size()==1 && Advisor.lastHintSeq==-1;
  Advisor.toggleHints();
  assert Advisor.panel().size()==2 && Advisor.lastHintSeq==3;
  Advisor.toggleHints();
  assert Advisor.lastHintSeq==3;
  Advisor.toggleControl();
  Advisor.toggleHints();
  assert Advisor.controlSeq==4 && Advisor.autoplay;
  Advisor.toggleControl();
  assert Advisor.hintsHidden() && Advisor.controlSeq==5;
 }
}
